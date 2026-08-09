from __future__ import annotations

from base64 import urlsafe_b64encode
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from mcp.server.auth.provider import AccessToken
from requests import Session
from starlette.testclient import TestClient

from tuebingen_plugin.config import Settings
from tuebingen_plugin.server import create_app


class _TokenVerifier:
    async def verify_token(self, token: str) -> AccessToken | None:
        if token != "valid":  # noqa: S105 - synthetic token fixture
            return None
        return AccessToken(
            token=token,
            client_id="agent",
            subject="auth0|student",
            scopes=["alma:read"],
        )


class _PersistentAlmaClient:
    def __init__(self) -> None:
        self.session = Session()

    def login(self, username: str, password: str) -> None:
        if (username, password) != ("student", "valid-password"):
            raise RuntimeError("invalid credentials")
        self.session.cookies.set(
            "JSESSIONID",
            "authenticated-session",
            domain="alma.uni-tuebingen.de",
            path="/",
            secure=True,
        )

    def fetch_account_profile(self) -> dict[str, str]:
        if self.session.cookies.get("JSESSIONID") != "authenticated-session":
            raise RuntimeError("not authenticated")
        return {"current_role": "student"}


def test_linked_alma_session_survives_app_restart(tmp_path: Path) -> None:
    settings = Settings(
        public_base_url="https://plugin.example",
        auth0_issuer="https://auth.example/",
        auth0_audience="https://plugin.example/mcp",
        allowed_hosts="plugin.example,testserver",
        allowed_origins="https://plugin.example",
        alma_session_database_path=tmp_path / "sessions.sqlite3",
        alma_session_encryption_key=urlsafe_b64encode(b"k" * 32).decode("ascii"),
    )
    mcp_headers = {
        "Accept": "application/json, text/event-stream",
        "Authorization": "Bearer valid",
    }

    app = create_app(
        settings,
        alma_client_factory=_PersistentAlmaClient,
        token_verifier=_TokenVerifier(),
    )
    with TestClient(app, base_url="https://plugin.example") as client:
        status = _call(client, "alma_connection_status", mcp_headers, request_id=1)
        connection_url = status["structuredContent"]["connection_url"]
        state = parse_qs(urlparse(connection_url).query)["state"][0]
        form = client.get(f"/connect/alma?state={state}")
        csrf = client.cookies["alma_csrf"]
        linked = client.post(
            "/connect/alma",
            data={
                "state": state,
                "csrf_token": csrf,
                "username": "student",
                "password": "valid-password",
            },
            headers={"Origin": "https://plugin.example"},
        )
        assert form.status_code == 200
        assert linked.status_code == 200

    restarted = create_app(
        settings,
        alma_client_factory=_PersistentAlmaClient,
        token_verifier=_TokenVerifier(),
    )
    with TestClient(restarted, base_url="https://plugin.example") as client:
        profile = _call(client, "alma_profile", mcp_headers, request_id=2)

    assert profile["isError"] is False
    assert profile["structuredContent"]["data"]["current_role"] == "student"


def _call(
    client: TestClient,
    tool_name: str,
    headers: dict[str, str],
    *,
    request_id: int,
) -> dict[str, object]:
    response = client.post(
        "/mcp",
        headers=headers,
        json={
            "jsonrpc": "2.0",
            "id": request_id,
            "method": "tools/call",
            "params": {"name": tool_name, "arguments": {}},
        },
    )
    assert response.status_code == 200
    return response.json()["result"]
