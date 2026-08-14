from __future__ import annotations

from collections.abc import Callable

import pytest
from starlette.applications import Starlette
from starlette.testclient import TestClient

from tuebingen_plugin.config import Settings
from tuebingen_plugin.connection_intents import ConnectionIntentRegistry
from tuebingen_plugin.connection_routes import connection_routes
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


def test_inline_widget_can_connect_with_one_time_csrf_without_cookie(
    settings: Settings,
) -> None:
    alma = _AlmaClient()
    client, intents, sessions = _client(settings, lambda: alma)
    intent = intents.issue("subject", purpose="connect")

    response = client.post(
        "/connect/alma",
        data={
            "channel": "widget",
            "state": intent.state,
            "csrf_token": intent.csrf_token,
            "username": "student",
            "password": "test-password",
        },
        headers={"Origin": "https://plugin.example"},
    )

    assert response.status_code == 200
    assert sessions.get("subject") is alma


def test_inline_widget_ignores_unrelated_fallback_cookie(settings: Settings) -> None:
    alma = _AlmaClient()
    client, intents, sessions = _client(settings, lambda: alma)
    fallback = intents.issue("other-subject", purpose="connect")
    client.get(f"/connect/alma?state={fallback.state}")
    inline = intents.issue("subject", purpose="connect")

    response = client.post(
        "/connect/alma",
        data={
            "channel": "widget",
            "state": inline.state,
            "csrf_token": inline.csrf_token,
            "username": "student",
            "password": "test-password",
        },
        headers={"Origin": "https://sandbox.example"},
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "*"
    assert sessions.get("subject") is alma


def test_connection_intent_can_retry_after_rejected_alma_login(
    settings: Settings,
) -> None:
    clients = [_AlmaClient(login_ok=False), _AlmaClient(login_ok=True)]
    client, intents, sessions = _client(settings, lambda: clients.pop(0))
    intent = intents.issue("subject", purpose="connect")
    payload = {
        "channel": "widget",
        "state": intent.state,
        "csrf_token": intent.csrf_token,
        "username": "student",
        "password": "test-password",
    }

    rejected = client.post(
        "/connect/alma",
        data=payload,
        headers={"Origin": "https://sandbox.example"},
    )
    accepted = client.post(
        "/connect/alma",
        data=payload,
        headers={"Origin": "https://sandbox.example"},
    )

    assert rejected.status_code == 401
    assert accepted.status_code == 200
    assert sessions.status("subject")["connected"] is True


def test_widget_connection_preflight_allows_form_post(settings: Settings) -> None:
    client, _, _ = _client(settings, _AlmaClient)

    response = client.options(
        "/connect/alma",
        headers={
            "Origin": "https://sandbox.example",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )

    assert response.status_code == 204
    assert response.headers["access-control-allow-origin"] == "*"
    assert "POST" in response.headers["access-control-allow-methods"]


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


def test_connection_accepts_null_origin_with_valid_double_submit_token(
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
        headers={"Origin": "null"},
    )

    assert response.status_code == 200
    assert sessions.get("subject") is alma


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
