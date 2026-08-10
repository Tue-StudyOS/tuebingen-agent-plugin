from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from threading import RLock
from time import time
from typing import Protocol

from requests.cookies import RequestsCookieJar, create_cookie

from tuebingen_plugin.errors import PluginError
from tuebingen_plugin.session_store import SessionStoreError, StoredSession


@dataclass(frozen=True)
class _Entry:
    client: object
    expires_at: float


class SessionStore(Protocol):
    def put(self, subject: str, payload: bytes, expires_at: float) -> None: ...

    def get(self, subject: str) -> StoredSession | None: ...

    def delete(self, subject: str) -> bool: ...


class AlmaSessionRegistry:
    """Alma cookie sessions keyed by an OAuth subject, optionally persisted."""

    def __init__(
        self,
        ttl_seconds: int,
        *,
        clock: Callable[[], float] = time,
        store: SessionStore | None = None,
        client_factory: Callable[[], object] | None = None,
        service_name: str = "Alma",
        storage_prefix: str = "",
    ) -> None:
        if (store is None) != (client_factory is None):
            raise ValueError("store and client_factory must be configured together")
        self._ttl_seconds = ttl_seconds
        self._clock = clock
        self._store = store
        self._client_factory = client_factory
        self._service_name = service_name
        self._storage_prefix = storage_prefix.strip()
        self._entries: dict[str, _Entry] = {}
        self._lock = RLock()

    def put(self, subject: str, client: object) -> float:
        expires_at = self._clock() + self._ttl_seconds
        self._persist(subject, client, expires_at)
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
                entry = self._restore(subject)
                if entry is None:
                    raise PluginError(
                        "connection_required",
                        f"Connect {self._service_name} before using this tool.",
                    )
                self._entries[subject] = entry
            if entry.expires_at <= self._clock():
                self._entries.pop(subject, None)
                expired = entry.client
            else:
                return entry.client
        _close_client(expired)
        self._delete_persisted(subject)
        raise PluginError(
            "session_expired",
            f"The {self._service_name} session expired; connect it again.",
        )

    def status(self, subject: str) -> dict[str, object]:
        try:
            self.get(subject)
        except PluginError as error:
            if error.code in {"connection_required", "session_expired"}:
                return {"connected": False}
            raise
        with self._lock:
            expires_at = self._entries[subject].expires_at
        return {"connected": True, "expires_at": expires_at}

    def refresh(self, subject: str) -> None:
        if self._store is None:
            return
        with self._lock:
            entry = self._entries.get(subject)
            if entry is None:
                return
            self._persist(subject, entry.client, entry.expires_at)

    def disconnect(self, subject: str) -> bool:
        with self._lock:
            entry = self._entries.pop(subject, None)
        persisted = self._delete_persisted(subject)
        if entry is not None:
            _close_client(entry.client)
        return entry is not None or persisted

    def _persist(self, subject: str, client: object, expires_at: float) -> None:
        if self._store is None:
            return
        try:
            self._store.put(
                self._storage_key(subject), _serialize_cookies(client), expires_at
            )
        except (SessionStoreError, TypeError, ValueError) as error:
            raise PluginError(
                "session_unavailable",
                f"The {self._service_name} session could not be stored securely.",
            ) from error

    def _restore(self, subject: str) -> _Entry | None:
        if self._store is None or self._client_factory is None:
            return None
        try:
            stored = self._store.get(self._storage_key(subject))
            if stored is None:
                return None
            if stored.expires_at <= self._clock():
                self._store.delete(self._storage_key(subject))
                return None
            client = self._client_factory()
            _restore_cookies(client, stored.payload)
            restore = getattr(client, "restore_authenticated_session", None)
            if callable(restore):
                restore()
            return _Entry(client=client, expires_at=stored.expires_at)
        except (SessionStoreError, TypeError, ValueError) as error:
            raise PluginError(
                "session_unavailable",
                f"The {self._service_name} session could not be restored securely.",
            ) from error

    def _delete_persisted(self, subject: str) -> bool:
        if self._store is None:
            return False
        try:
            return self._store.delete(self._storage_key(subject))
        except SessionStoreError as error:
            raise PluginError(
                "session_unavailable",
                f"The {self._service_name} session could not be removed securely.",
            ) from error

    def _storage_key(self, subject: str) -> str:
        return f"{self._storage_prefix}:{subject}" if self._storage_prefix else subject


def _close_client(client: object) -> None:
    close = getattr(client, "close", None)
    if callable(close):
        close()
        return
    session = getattr(client, "session", None)
    close = getattr(session, "close", None)
    if callable(close):
        close()


def _serialize_cookies(client: object) -> bytes:
    jar = _cookie_jar(client)
    cookies = [
        {
            "name": cookie.name,
            "value": cookie.value,
            "domain": cookie.domain,
            "path": cookie.path,
            "secure": cookie.secure,
            "expires": cookie.expires,
            "rest": dict(getattr(cookie, "_rest", {})),
        }
        for cookie in jar
    ]
    return json.dumps(cookies, separators=(",", ":"), sort_keys=True).encode("utf-8")


def _restore_cookies(client: object, payload: bytes) -> None:
    decoded = json.loads(payload)
    if not isinstance(decoded, list):
        raise ValueError("stored cookie payload is invalid")
    jar = _cookie_jar(client)
    for item in decoded:
        if not isinstance(item, dict):
            raise ValueError("stored cookie payload is invalid")
        jar.set_cookie(create_cookie(**item))


def _cookie_jar(client: object) -> RequestsCookieJar:
    session = getattr(client, "session", None)
    jar = getattr(session, "cookies", None)
    if not isinstance(jar, RequestsCookieJar):
        raise TypeError("service client does not expose a requests cookie jar")
    return jar
