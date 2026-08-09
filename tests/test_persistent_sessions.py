from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from requests import Session

from tuebingen_plugin.errors import PluginError
from tuebingen_plugin.session_store import EncryptedSQLiteSessionStore
from tuebingen_plugin.sessions import AlmaSessionRegistry

_KEY = b"k" * 32


class _AlmaClient:
    def __init__(self) -> None:
        self.session = Session()


def _store(path: Path) -> EncryptedSQLiteSessionStore:
    return EncryptedSQLiteSessionStore(path, encryption_key=_KEY)


def _registry(path: Path, *, clock: object = None) -> AlmaSessionRegistry:
    kwargs = {} if clock is None else {"clock": clock}
    return AlmaSessionRegistry(
        ttl_seconds=60,
        store=_store(path),
        client_factory=_AlmaClient,
        **kwargs,
    )


def test_encrypted_session_survives_registry_restart(tmp_path: Path) -> None:
    database = tmp_path / "sessions.sqlite3"
    client = _AlmaClient()
    client.session.cookies.set(
        "JSESSIONID",
        "private-cookie-value",
        domain="alma.uni-tuebingen.de",
        path="/alma",
        secure=True,
    )
    _registry(database).put("auth0|student", client)

    restored = _registry(database).get("auth0|student")

    assert isinstance(restored, _AlmaClient)
    cookie = next(iter(restored.session.cookies))
    assert cookie.name == "JSESSIONID"
    assert cookie.value == "private-cookie-value"
    assert cookie.domain == "alma.uni-tuebingen.de"
    assert cookie.path == "/alma"
    assert cookie.secure is True
    database_bytes = database.read_bytes()
    assert b"private-cookie-value" not in database_bytes
    assert b"auth0|student" not in database_bytes


def test_disconnect_removes_persisted_session(tmp_path: Path) -> None:
    database = tmp_path / "sessions.sqlite3"
    first = _registry(database)
    first.put("auth0|student", _AlmaClient())

    assert first.disconnect("auth0|student") is True
    assert _registry(database).status("auth0|student") == {"connected": False}


def test_refresh_persists_rotated_cookie_without_extending_expiry(tmp_path: Path) -> None:
    database = tmp_path / "sessions.sqlite3"
    current = [1000.0]
    registry = _registry(database, clock=lambda: current[0])
    client = _AlmaClient()
    client.session.cookies.set("JSESSIONID", "first")
    expires_at = registry.put("auth0|student", client)

    current[0] = 1010.0
    client.session.cookies.set("JSESSIONID", "rotated")
    registry.refresh("auth0|student")
    restored_registry = _registry(database, clock=lambda: current[0])
    restored = restored_registry.get("auth0|student")

    assert isinstance(restored, _AlmaClient)
    assert restored.session.cookies.get("JSESSIONID") == "rotated"
    assert restored_registry.status("auth0|student")["expires_at"] == expires_at


def test_expired_persisted_session_is_deleted(tmp_path: Path) -> None:
    database = tmp_path / "sessions.sqlite3"
    current = [1000.0]
    first = _registry(database, clock=lambda: current[0])
    first.put("auth0|student", _AlmaClient())

    current[0] = 1061.0
    assert _registry(database, clock=lambda: current[0]).status("auth0|student") == {
        "connected": False
    }
    assert _store(database).get("auth0|student") is None


def test_tampered_encrypted_session_fails_closed(tmp_path: Path) -> None:
    database = tmp_path / "sessions.sqlite3"
    _registry(database).put("auth0|student", _AlmaClient())
    with sqlite3.connect(database) as connection:
        connection.execute(
            "UPDATE alma_sessions SET encrypted_payload = ?", (b"tampered-record",)
        )
    restarted = _registry(database)

    with pytest.raises(PluginError) as error:
        restarted.get("auth0|student")

    assert error.value.code == "session_unavailable"
