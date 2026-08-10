from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

import anyio

from tuebingen_plugin.sessions import AlmaSessionRegistry

ClientFactory = Callable[[], object]
Authenticator = Callable[[object, str, str], Awaitable[None]]


@dataclass(frozen=True)
class OAuthServiceConnector:
    scope: str
    label: str
    sessions: AlmaSessionRegistry
    client_factory: ClientFactory
    authenticate: Authenticator


async def authenticate_login(client: object, username: str, password: str) -> None:
    login = getattr(client, "login", None)
    if not callable(login):
        raise TypeError("service client does not expose login")
    await anyio.to_thread.run_sync(login, username, password)


def close_service(client: object) -> None:
    session = getattr(client, "session", None)
    close = getattr(session, "close", None)
    if callable(close):
        close()
