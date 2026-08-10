from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from typing import Literal

import anyio

from tuebingen_plugin.sessions import AlmaSessionRegistry

ClientFactory = Callable[[], object]
Authenticator = Callable[[object, str, str], Awaitable[None]]
CredentialGroup = Literal["university", "ppi"]


@dataclass(frozen=True)
class OAuthServiceConnector:
    scope: str
    label: str
    credential_group: CredentialGroup
    sessions: AlmaSessionRegistry
    client_factory: ClientFactory
    authenticate: Authenticator


async def authenticate_login(client: object, username: str, password: str) -> None:
    login = getattr(client, "login", None)
    if not callable(login):
        raise TypeError("service client does not expose login")
    await anyio.to_thread.run_sync(login, username, password)


def close_service(client: object) -> None:
    close = getattr(client, "close", None)
    if callable(close):
        close()
        return
    session = getattr(client, "session", None)
    close = getattr(session, "close", None)
    if callable(close):
        close()


def disconnect_scoped_sessions(
    subject: str,
    scopes: list[str],
    sessions_by_scope: Mapping[str, AlmaSessionRegistry],
) -> None:
    for scope in scopes:
        registry = sessions_by_scope.get(scope)
        if registry is not None:
            registry.disconnect(subject)
