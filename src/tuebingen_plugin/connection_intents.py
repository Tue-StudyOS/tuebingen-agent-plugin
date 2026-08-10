from __future__ import annotations

import secrets
from collections.abc import Callable
from dataclasses import dataclass
from threading import RLock
from time import time

from tuebingen_plugin.errors import PluginError


@dataclass(frozen=True)
class ConnectionIntent:
    state: str
    csrf_token: str
    subject: str
    purpose: str
    expires_at: float


class ConnectionIntentRegistry:
    """Short-lived one-time browser handoffs bound to an OAuth subject."""

    def __init__(self, ttl_seconds: int, *, clock: Callable[[], float] = time) -> None:
        self._ttl_seconds = ttl_seconds
        self._clock = clock
        self._entries: dict[str, ConnectionIntent] = {}
        self._lock = RLock()

    def issue(self, subject: str, *, purpose: str) -> ConnectionIntent:
        intent = ConnectionIntent(
            state=secrets.token_urlsafe(32),
            csrf_token=secrets.token_urlsafe(32),
            subject=subject,
            purpose=purpose,
            expires_at=self._clock() + self._ttl_seconds,
        )
        with self._lock:
            self._entries[intent.state] = intent
        return intent

    def peek(self, state: str) -> ConnectionIntent:
        with self._lock:
            intent = self._entries.get(state)
            if intent is None or intent.expires_at <= self._clock():
                self._entries.pop(state, None)
                raise PluginError(
                    "invalid_request", "This connection link is invalid or expired."
                )
            return intent

    def consume(self, state: str, csrf_token: str, *, purpose: str) -> ConnectionIntent:
        intent = self.verify(state, csrf_token, purpose=purpose)
        with self._lock:
            current = self._entries.pop(state, None)
        if current is not intent:
            raise PluginError("invalid_request", "This connection link was already used.")
        return intent

    def verify(self, state: str, csrf_token: str, *, purpose: str) -> ConnectionIntent:
        intent = self.peek(state)
        if intent.purpose != purpose or not secrets.compare_digest(
            intent.csrf_token, csrf_token
        ):
            raise PluginError(
                "invalid_request", "The connection request could not be verified."
            )
        return intent
