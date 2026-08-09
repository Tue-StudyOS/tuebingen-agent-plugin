from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from threading import RLock
from time import time

from tuebingen_plugin.errors import PluginError


@dataclass(frozen=True)
class _Entry:
    client: object
    expires_at: float


class AlmaSessionRegistry:
    """Process-local Alma cookie sessions keyed by an OAuth subject."""

    def __init__(self, ttl_seconds: int, *, clock: Callable[[], float] = time) -> None:
        self._ttl_seconds = ttl_seconds
        self._clock = clock
        self._entries: dict[str, _Entry] = {}
        self._lock = RLock()

    def put(self, subject: str, client: object) -> float:
        expires_at = self._clock() + self._ttl_seconds
        with self._lock:
            previous = self._entries.pop(subject, None)
            self._entries[subject] = _Entry(client=client, expires_at=expires_at)
        if previous is not None:
            _close_client(previous.client)
        return expires_at

    def get(self, subject: str) -> object:
        with self._lock:
            entry = self._entries.get(subject)
            if entry is None:
                raise PluginError(
                    "connection_required", "Link Alma before using this tool."
                )
            if entry.expires_at <= self._clock():
                self._entries.pop(subject, None)
                expired = entry.client
            else:
                return entry.client
        _close_client(expired)
        raise PluginError("session_expired", "The Alma session expired; link Alma again.")

    def status(self, subject: str) -> dict[str, object]:
        with self._lock:
            entry = self._entries.get(subject)
            if entry is None:
                return {"connected": False}
            if entry.expires_at > self._clock():
                return {"connected": True, "expires_at": entry.expires_at}
            self._entries.pop(subject, None)
        _close_client(entry.client)
        return {"connected": False}

    def disconnect(self, subject: str) -> bool:
        with self._lock:
            entry = self._entries.pop(subject, None)
        if entry is None:
            return False
        _close_client(entry.client)
        return True


def _close_client(client: object) -> None:
    session = getattr(client, "session", None)
    close = getattr(session, "close", None)
    if callable(close):
        close()
