from __future__ import annotations

import base64
import hashlib
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from requests import Session
from starlette.testclient import TestClient

from tuebingen_plugin.config import Settings
from tuebingen_plugin.server import create_app


class _PpiClient:
    instances: list[_PpiClient] = []

    def __init__(self) -> None:
        self.session = Session()
        self.restored = False
        self.__class__.instances.append(self)

    def login(self, username: str, password: str) -> None:
        if (username, password) != ("zxabc12", "ppi-password"):
            raise RuntimeError("rejected")
        self.session.cookies.set("PPI", "session-cookie", domain="ppi.example")
        self.restored = True

    def restore_authenticated_session(self) -> None:
        self.restored = True

    def fetch_lecture_catalog(self) -> dict[str, object]:
        if not self.restored or self.session.cookies.get("PPI") != "session-cookie":
            raise RuntimeError("not authenticated")
        return {"tokens": 2, "lectures": []}

    def close(self) -> None:
        self.session.close()
        self.restored = False


class _RejectIfUsed:
    def __init__(self) -> None:
        raise AssertionError("unselected University services must not be created")


def _settings(tmp_path: Path) -> Settings:
    return Settings(
        public_base_url="https://plugin.example",
        allowed_hosts="plugin.example,testserver",
        allowed_origins="https://plugin.example",
        state_database_path=tmp_path / "state.sqlite3",
        state_encryption_key=base64.urlsafe_b64encode(b"k" * 32).decode(),
    )


def _challenge(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode()).digest()
    return base64.urlsafe_b64encode(digest).decode().rstrip("=")


def test_ppi_uses_separate_credentials_and_restores_only_its_cookie(tmp_path: Path) -> None:
    _PpiClient.instances.clear()
    settings = _settings(tmp_path)
    verifier = "p" * 48
    factories = {
        "alma_client_factory": _RejectIfUsed,
        "ilias_client_factory": _RejectIfUsed,
        "moodle_client_factory": _RejectIfUsed,
        "ppi_client_factory": _PpiClient,
    }
    app = create_app(settings, **factories)

    with TestClient(app, base_url="https://plugin.example") as client:
        registration = client.post(
            "/register",
            json={
                "redirect_uris": ["https://chatgpt.com/connector/oauth/callback"],
                "token_endpoint_auth_method": "none",
                "grant_types": ["authorization_code", "refresh_token"],
                "response_types": ["code"],
                "scope": "ppi:read",
            },
        ).json()
        authorization = client.get(
            "/authorize",
            params={
                "client_id": registration["client_id"],
                "redirect_uri": "https://chatgpt.com/connector/oauth/callback",
                "response_type": "code",
                "code_challenge": _challenge(verifier),
                "code_challenge_method": "S256",
                "scope": "ppi:read",
                "resource": "https://plugin.example/mcp",
            },
            follow_redirects=False,
        )
        login_url = authorization.headers["location"]
        form = client.get(login_url)
        assert "Connect PPI" in form.text
        assert "Separate PPI password" in form.text
        assert "University password" not in form.text
        request_id = parse_qs(urlparse(login_url).query)["request"][0]
        approved = client.post(
            "/oauth/university",
            data={
                "request": request_id,
                "csrf_token": client.cookies["oauth_csrf"],
                "ppi_username": "zxabc12",
                "ppi_password": "ppi-password",
            },
            headers={"Origin": "null"},
            follow_redirects=False,
        )
        callback = parse_qs(urlparse(approved.headers["location"]).query)
        token = client.post(
            "/token",
            data={
                "grant_type": "authorization_code",
                "client_id": registration["client_id"],
                "code": callback["code"][0],
                "code_verifier": verifier,
                "redirect_uri": "https://chatgpt.com/connector/oauth/callback",
                "resource": "https://plugin.example/mcp",
            },
        ).json()["access_token"]
        first = _call(client, token)

    assert first["isError"] is False
    assert len(_PpiClient.instances) == 1

    restarted = create_app(settings, ppi_client_factory=_PpiClient)
    with TestClient(restarted, base_url="https://plugin.example") as client:
        restored = _call(client, token)

    assert restored["isError"] is False
    assert len(_PpiClient.instances) == 2
    assert _PpiClient.instances[-1].restored is True


def _call(client: TestClient, token: str) -> dict[str, object]:
    response = client.post(
        "/mcp",
        headers={
            "Accept": "application/json, text/event-stream",
            "Authorization": f"Bearer {token}",
        },
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": "ppi_lecture_catalog", "arguments": {}},
        },
    )
    return response.json()["result"]
