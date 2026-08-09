from __future__ import annotations

from collections.abc import Callable

import pytest
from requests import Session
from starlette.applications import Starlette
from starlette.testclient import TestClient

from tuebingen_plugin.config import Settings
from tuebingen_plugin.connection_intents import ConnectionIntentRegistry
from tuebingen_plugin.connection_routes import connection_routes
from tuebingen_plugin.session_store import SessionStoreError, StoredSession
from tuebingen_plugin.sessions import AlmaSessionRegistry


class _HttpSession:
    def __init__(self) -> None:
        self.closed = False

    def close(self) -> None:
        self.closed = True


class _AlmaClient:
    def __init__(self, login_ok: bool = True) -> None:
        self.session = _HttpSession()
        self._login_ok = login_ok
        self.login_calls: list[tuple[str, str]] = []

    def login(self, username: str, password: str) -> str:
        self.login_calls.append((username, password))
        if not self._login_ok:
            raise RuntimeError(f"rejected {username}:{password}")
        return "ok"

    def fetch_account_profile(self) -> dict[str, str]:
        return {"current_role": "student"}


@pytest.fixture
def settings() -> Settings:
    return Settings(
        public_base_url="https://plugin.example",
        auth0_issuer="https://auth.example/",
        auth0_audience="https://plugin.example/mcp",
        allowed_origins="https://plugin.example",
    )


def _client(
    settings: Settings,
    factory: Callable[[], object],
) -> tuple[TestClient, ConnectionIntentRegistry, AlmaSessionRegistry]:
    intents = ConnectionIntentRegistry(ttl_seconds=60)
    sessions = AlmaSessionRegistry(ttl_seconds=60)
    app = Starlette(
        routes=connection_routes(
            settings,
            intents=intents,
            sessions=sessions,
            client_factory=factory,
        )
    )
    return TestClient(app, base_url="https://plugin.example"), intents, sessions


def test_connection_form_has_security_headers_and_no_credential_query(
    settings: Settings,
) -> None:
    client, intents, _ = _client(settings, _AlmaClient)
    intent = intents.issue("subject", purpose="connect")

    response = client.get(f"/connect/alma?state={intent.state}")

    assert response.status_code == 200
    assert 'name="password" type="password"' in response.text
    assert "no-store" in response.headers["cache-control"]
    assert response.headers["x-frame-options"] == "DENY"
    assert "alma_csrf=" in response.headers["set-cookie"]
    assert "Secure" in response.headers["set-cookie"]


def test_connection_post_creates_session_without_persisting_password(
    settings: Settings,
) -> None:
    alma = _AlmaClient()
    client, intents, sessions = _client(settings, lambda: alma)
    intent = intents.issue("subject", purpose="connect")
    client.get(f"/connect/alma?state={intent.state}")

    response = client.post(
        "/connect/alma",
        data={
            "state": intent.state,
            "csrf_token": intent.csrf_token,
            "username": "student",
            "password": "test-password",
        },
        headers={"Origin": "https://plugin.example"},
    )

    assert response.status_code == 200
    assert "connected" in response.text.lower()
    assert sessions.get("subject") is alma
    assert not hasattr(alma, "password")


def test_connection_rejects_bad_origin_and_returns_generic_login_error(
    settings: Settings,
) -> None:
    alma = _AlmaClient(login_ok=False)
    client, intents, sessions = _client(settings, lambda: alma)
    intent = intents.issue("subject", purpose="connect")
    client.get(f"/connect/alma?state={intent.state}")

    forbidden = client.post(
        "/connect/alma",
        data={"state": intent.state, "csrf_token": intent.csrf_token},
        headers={"Origin": "https://attacker.example"},
    )
    assert forbidden.status_code == 403

    response = client.post(
        "/connect/alma",
        data={
            "state": intent.state,
            "csrf_token": intent.csrf_token,
            "username": "student",
            "password": "secret-value",
        },
        headers={"Origin": "https://plugin.example"},
    )
    assert response.status_code == 401
    assert "secret-value" not in response.text
    assert "student" not in response.text
    assert sessions.status("subject") == {"connected": False}


def test_disconnect_removes_session(settings: Settings) -> None:
    alma = _AlmaClient()
    client, intents, sessions = _client(settings, lambda: alma)
    sessions.put("subject", alma)
    intent = intents.issue("subject", purpose="disconnect")
    client.get(f"/disconnect/alma?state={intent.state}")

    response = client.post(
        "/disconnect/alma",
        data={"state": intent.state, "csrf_token": intent.csrf_token},
        headers={"Origin": "https://plugin.example"},
    )

    assert response.status_code == 200
    assert sessions.status("subject") == {"connected": False}
    assert alma.session.closed is True


class _FailingStore:
    def put(self, subject: str, payload: bytes, expires_at: float) -> None:
        raise SessionStoreError("disk unavailable")

    def get(self, subject: str) -> StoredSession | None:
        return None

    def delete(self, subject: str) -> bool:
        return False


class _TrackingSession(Session):
    def __init__(self) -> None:
        super().__init__()
        self.was_closed = False

    def close(self) -> None:
        self.was_closed = True
        super().close()


class _PersistableAlmaClient:
    def __init__(self) -> None:
        self.session = _TrackingSession()

    def login(self, username: str, password: str) -> None:
        self.session.cookies.set("session", "value")

    def fetch_account_profile(self) -> dict[str, str]:
        return {"current_role": "student"}


def test_connection_fails_safely_when_encrypted_store_is_unavailable(
    settings: Settings,
) -> None:
    alma = _PersistableAlmaClient()
    intents = ConnectionIntentRegistry(ttl_seconds=60)
    sessions = AlmaSessionRegistry(
        ttl_seconds=60,
        store=_FailingStore(),
        client_factory=_PersistableAlmaClient,
    )
    app = Starlette(
        routes=connection_routes(
            settings,
            intents=intents,
            sessions=sessions,
            client_factory=lambda: alma,
        )
    )
    client = TestClient(app, base_url="https://plugin.example")
    intent = intents.issue("subject", purpose="connect")
    client.get(f"/connect/alma?state={intent.state}")

    response = client.post(
        "/connect/alma",
        data={
            "state": intent.state,
            "csrf_token": intent.csrf_token,
            "username": "student",
            "password": "valid-password",
        },
        headers={"Origin": "https://plugin.example"},
    )

    assert response.status_code == 503
    assert alma.session.was_closed is True
    assert sessions.status("subject") == {"connected": False}
