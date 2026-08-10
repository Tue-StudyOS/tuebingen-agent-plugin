from __future__ import annotations

from collections.abc import Callable
from typing import Protocol

import anyio


class AlmaConnectionClient(Protocol):
    session: object

    def login(self, username: str, password: str) -> object: ...

    def fetch_account_profile(self) -> object: ...


ClientFactory = Callable[[], AlmaConnectionClient]


async def authenticate_alma(
    client: AlmaConnectionClient, username: str, password: str
) -> None:
    await anyio.to_thread.run_sync(_authenticate, client, username, password)


def close_alma(client: AlmaConnectionClient) -> None:
    close = getattr(client.session, "close", None)
    if callable(close):
        close()


def _authenticate(client: AlmaConnectionClient, username: str, password: str) -> None:
    client.login(username, password)
    client.fetch_account_profile()
