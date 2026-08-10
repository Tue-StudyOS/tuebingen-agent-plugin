from __future__ import annotations

import base64
import hashlib
from urllib.parse import parse_qs, urlparse

from requests import Session
from starlette.testclient import TestClient

from tuebingen_plugin.config import Settings
from tuebingen_plugin.server import create_app


class _AlmaClient:
    def __init__(self) -> None:
        self.session = Session()

    def login(self, username: str, password: str) -> None:
        if (username, password) != ("student", "valid-password"):
            raise RuntimeError("invalid credentials")
        self.session.cookies.set("JSESSIONID", "session-cookie")

    def fetch_account_profile(self) -> dict[str, str]:
        if self.session.cookies.get("JSESSIONID") != "session-cookie":
            raise RuntimeError("not authenticated")
        return {"current_role": "student"}


def _challenge(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode()).digest()
    return base64.urlsafe_b64encode(digest).decode().rstrip("=")


def test_self_hosted_oauth_login_authorizes_private_alma_tool() -> None:
    settings = Settings(
        public_base_url="https://plugin.example",
        allowed_hosts="plugin.example,testserver",
        allowed_origins="https://plugin.example",
    )
    app = create_app(settings, alma_client_factory=_AlmaClient)
    verifier = "a" * 48

    with TestClient(app, base_url="https://plugin.example") as client:
        metadata = client.get("/.well-known/oauth-authorization-server").json()
        assert metadata["issuer"] == "https://plugin.example/"
        assert metadata["registration_endpoint"] == "https://plugin.example/register"

        registered = client.post(
            "/register",
            json={
                "redirect_uris": ["https://chatgpt.com/connector/oauth/callback"],
                "token_endpoint_auth_method": "none",
                "grant_types": ["authorization_code", "refresh_token"],
                "response_types": ["code"],
                "scope": "alma:read",
                "client_name": "ChatGPT local test",
            },
        )
        assert registered.status_code == 201
        client_id = registered.json()["client_id"]

        authorize = client.get(
            "/authorize",
            params={
                "client_id": client_id,
                "redirect_uri": "https://chatgpt.com/connector/oauth/callback",
                "response_type": "code",
                "code_challenge": _challenge(verifier),
                "code_challenge_method": "S256",
                "state": "agent-state",
                "scope": "alma:read",
                "resource": "https://plugin.example/mcp",
            },
            follow_redirects=False,
        )
        assert authorize.status_code == 302
        login_url = authorize.headers["location"]
        assert urlparse(login_url).path == "/oauth/university"

        login_form = client.get(login_url)
        assert login_form.status_code == 200
        assert "University username" in login_form.text
        assert "Auth0" not in login_form.text
        assert "form-action" not in login_form.headers["content-security-policy"]
        request_id = parse_qs(urlparse(login_url).query)["request"][0]
        csrf = client.cookies["oauth_csrf"]

        approved = client.post(
            "/oauth/university",
            data={
                "request": request_id,
                "csrf_token": csrf,
                "username": "student",
                "password": "valid-password",
            },
            headers={"Origin": "null"},
            follow_redirects=False,
        )
        assert approved.status_code == 302
        callback = urlparse(approved.headers["location"])
        callback_query = parse_qs(callback.query)
        assert callback_query["state"] == ["agent-state"]
        assert callback_query["iss"] == ["https://plugin.example"]

        token = client.post(
            "/token",
            data={
                "grant_type": "authorization_code",
                "client_id": client_id,
                "code": callback_query["code"][0],
                "code_verifier": verifier,
                "redirect_uri": "https://chatgpt.com/connector/oauth/callback",
                "resource": "https://plugin.example/mcp",
            },
        )
        assert token.status_code == 200
        token_payload = token.json()
        assert token_payload["scope"] == "alma:read"
        assert token_payload["refresh_token"]

        profile = client.post(
            "/mcp",
            headers={
                "Accept": "application/json, text/event-stream",
                "Authorization": f"Bearer {token_payload['access_token']}",
            },
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {"name": "alma_profile", "arguments": {}},
            },
        )

    assert profile.status_code == 200
    result = profile.json()["result"]
    assert result["isError"] is False
    assert result["structuredContent"]["data"]["current_role"] == "student"
