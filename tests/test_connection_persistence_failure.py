from __future__ import annotations

from requests import Session
from starlette.applications import Starlette
from starlette.testclient import TestClient

from tuebingen_plugin.config import Settings
from tuebingen_plugin.connection_intents import ConnectionIntentRegistry
from tuebingen_plugin.connection_routes import connection_routes
from tuebingen_plugin.session_store import SessionStoreError, StoredSession
from tuebingen_plugin.sessions import AlmaSessionRegistry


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


def test_connection_fails_safely_when_encrypted_store_is_unavailable() -> None:
    settings = Settings(
        public_base_url="https://plugin.example",
        allowed_origins="https://plugin.example",
    )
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
