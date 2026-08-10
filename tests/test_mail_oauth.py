from __future__ import annotations

import base64
import hashlib
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from starlette.testclient import TestClient

from tuebingen_plugin.config import Settings
from tuebingen_plugin.server import create_app


class _MailClient:
    instances: list[_MailClient] = []

    def __init__(self) -> None:
        self.closed = False
        self.connected = False
        self.__class__.instances.append(self)

    def login(self, username: str, password: str) -> None:
        if (username, password) != ("student", "valid-password"):
            raise RuntimeError("rejected")
        self.connected = True

    def list_mailboxes(self) -> list[dict[str, object]]:
        if not self.connected:
            raise RuntimeError("not connected")
        return [{"name": "INBOX", "label": "Inbox", "unread_count": 1}]

    def close(self) -> None:
        self.closed = True
        self.connected = False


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


def test_mail_oauth_is_independent_and_session_is_transient(tmp_path: Path) -> None:
    _MailClient.instances.clear()
    settings = _settings(tmp_path)
    verifier = "m" * 48
    app = create_app(
        settings,
        alma_client_factory=_RejectIfUsed,
        ilias_client_factory=_RejectIfUsed,
        moodle_client_factory=_RejectIfUsed,
        mail_client_factory=_MailClient,
    )

    with TestClient(app, base_url="https://plugin.example") as client:
        registration = client.post(
            "/register",
            json={
                "redirect_uris": ["https://chatgpt.com/connector/oauth/callback"],
                "token_endpoint_auth_method": "none",
                "grant_types": ["authorization_code", "refresh_token"],
                "response_types": ["code"],
                "scope": "mail:read",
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
                "state": "agent-state",
                "scope": "mail:read",
                "resource": "https://plugin.example/mcp",
            },
            follow_redirects=False,
        )
        login_url = authorization.headers["location"]
        form = client.get(login_url)
        assert "Connect Mail" in form.text
        assert "University password" in form.text
        assert "Separate PPI password" not in form.text
        request_id = parse_qs(urlparse(login_url).query)["request"][0]
        approved = client.post(
            "/oauth/university",
            data={
                "request": request_id,
                "csrf_token": client.cookies["oauth_csrf"],
                "username": "student",
                "password": "valid-password",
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
        ).json()
        connected = _call(client, token["access_token"])

    assert connected["isError"] is False
    assert len(_MailClient.instances) == 1

    restarted = create_app(settings, mail_client_factory=_MailClient)
    with TestClient(restarted, base_url="https://plugin.example") as client:
        missing = _call(client, token["access_token"])

    assert missing["isError"] is True
    assert missing["structuredContent"]["error"]["code"] == "connection_required"
    assert len(_MailClient.instances) == 1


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
            "params": {"name": "mail_mailboxes", "arguments": {}},
        },
    )
    return response.json()["result"]
