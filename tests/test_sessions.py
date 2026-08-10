from __future__ import annotations

import pytest

from tuebingen_plugin.errors import PluginError
from tuebingen_plugin.sessions import AlmaSessionRegistry


class _HttpSession:
    def __init__(self) -> None:
        self.closed = False

    def close(self) -> None:
        self.closed = True


class _AlmaClient:
    def __init__(self) -> None:
        self.session = _HttpSession()


class _ClosableClient:
    def __init__(self) -> None:
        self.closed = False

    def close(self) -> None:
        self.closed = True


def test_registry_replaces_and_closes_previous_session() -> None:
    now = 1000.0
    registry = AlmaSessionRegistry(ttl_seconds=60, clock=lambda: now)
    first = _AlmaClient()
    second = _AlmaClient()

    registry.put("subject", first)
    registry.put("subject", second)

    assert first.session.closed is True
    assert registry.get("subject") is second
    assert registry.status("subject")["expires_at"] == 1060.0


def test_registry_expires_and_disconnects_sessions() -> None:
    current = [1000.0]
    registry = AlmaSessionRegistry(ttl_seconds=60, clock=lambda: current[0])
    client = _AlmaClient()
    registry.put("subject", client)

    current[0] = 1061.0
    with pytest.raises(PluginError) as error:
        registry.get("subject")
    assert error.value.code == "session_expired"
    assert client.session.closed is True

    replacement = _AlmaClient()
    registry.put("subject", replacement)
    assert registry.disconnect("subject") is True
    assert replacement.session.closed is True
    assert registry.disconnect("subject") is False


def test_new_registry_has_no_persisted_sessions() -> None:
    first = AlmaSessionRegistry(ttl_seconds=60)
    first.put("subject", _AlmaClient())

    restarted = AlmaSessionRegistry(ttl_seconds=60)

    assert restarted.status("subject") == {"connected": False}


def test_registry_prefers_client_close_for_non_http_services() -> None:
    registry = AlmaSessionRegistry(ttl_seconds=60)
    client = _ClosableClient()
    registry.put("subject", client)

    registry.disconnect("subject")

    assert client.closed is True
