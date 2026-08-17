from __future__ import annotations

import base64
import hashlib
from urllib.parse import parse_qs, urlparse

from requests import Session
from starlette.testclient import TestClient

from tuebingen_plugin.config import Settings
from tuebingen_plugin.server import create_app


class _IliasClient:
    def __init__(self) -> None:
        self.session = Session()

    def login(self, username: str, password: str) -> None:
        if (username, password) != ("student", "valid-password"):
            raise RuntimeError("invalid credentials")
        self.session.cookies.set("ILIAS", "session-cookie")

    def fetch_membership_overview(self) -> list[dict[str, str]]:
        if self.session.cookies.get("ILIAS") != "session-cookie":
            raise RuntimeError("not authenticated")
        return [{"title": "AI Lab"}]


class _RejectIfUsed:
    def __init__(self) -> None:
        raise AssertionError("a deselected service must not be created")


def _challenge(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode()).digest()
    return base64.urlsafe_b64encode(digest).decode().rstrip("=")


def test_oauth_login_creates_only_the_user_selected_ilias_session() -> None:
    settings = Settings(
        public_base_url="https://plugin.example",
        allowed_hosts="plugin.example,testserver",
        allowed_origins="https://plugin.example",
    )
    app = create_app(
        settings,
        alma_client_factory=_RejectIfUsed,
        ilias_client_factory=_IliasClient,
    )
    verifier = "b" * 48

    with TestClient(app, base_url="https://plugin.example") as client:
        registration = client.post(
            "/register",
            json={
                "redirect_uris": ["https://chatgpt.com/connector/oauth/callback"],
                "token_endpoint_auth_method": "none",
                "grant_types": ["authorization_code", "refresh_token"],
                "response_types": ["code"],
                "scope": "alma:read ilias:read",
            },
        )
        assert registration.status_code == 201
        client_id = registration.json()["client_id"]
        authorization = client.get(
            "/authorize",
            params={
                "client_id": client_id,
                "redirect_uri": "https://chatgpt.com/connector/oauth/callback",
                "response_type": "code",
                "code_challenge": _challenge(verifier),
                "code_challenge_method": "S256",
                "state": "agent-state",
                "scope": "alma:read ilias:read",
                "resource": "https://plugin.example/mcp",
            },
            follow_redirects=False,
        )
        login_url = authorization.headers["location"]
        login_form = client.get(login_url)
        assert "Connect your study services" in login_form.text
        assert "Alma" in login_form.text
        assert "ILIAS" in login_form.text
        request_id = parse_qs(urlparse(login_url).query)["request"][0]
        approved = client.post(
            "/oauth/university",
            data={
                "request": request_id,
                "csrf_token": client.cookies["oauth_csrf"],
                "scope_selection": "1",
                "scope": "ilias:read",
                "username": "student",
                "password": "valid-password",
            },
            headers={"Origin": "null"},
            follow_redirects=False,
        )
        callback = parse_qs(urlparse(approved.headers["location"]).query)
        token_response = client.post(
            "/token",
            data={
                "grant_type": "authorization_code",
                "client_id": client_id,
                "code": callback["code"][0],
                "code_verifier": verifier,
                "redirect_uri": "https://chatgpt.com/connector/oauth/callback",
                "resource": "https://plugin.example/mcp",
            },
        ).json()
        assert token_response["scope"] == "ilias:read"
        result = client.post(
            "/mcp",
            headers={
                "Accept": "application/json, text/event-stream",
                "Authorization": f"Bearer {token_response['access_token']}",
            },
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {"name": "ilias_memberships", "arguments": {}},
            },
        ).json()["result"]

    assert result["isError"] is False
    assert result["structuredContent"]["data"] == [{"title": "AI Lab"}]
