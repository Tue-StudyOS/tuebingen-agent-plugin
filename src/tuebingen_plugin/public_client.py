from __future__ import annotations

from collections.abc import Callable
from functools import partial
from typing import Annotated, Protocol, cast

import anyio
from mcp.types import ToolAnnotations
from pydantic import Field
from tue_api_wrapper.sdk.public import TuebingenPublicClient  # type: ignore[import-untyped]

NOAUTH = {"securitySchemes": [{"type": "noauth"}]}
READ_ONLY = ToolAnnotations(
    read_only_hint=True,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=True,
)
Limit = Annotated[int, Field(ge=1, le=100)]


class AlmaPublic(Protocol):
    def search_modules(self, query: str, *, max_results: int = 20) -> object: ...

    def current_lectures(
        self, *, date: str | None = None, limit: int | None = 20
    ) -> object: ...


class CampusPublic(Protocol):
    def events(self, *, query: str = "", limit: int = 24) -> object: ...

    def canteens(self, *, menu_date: str | None = None) -> object: ...

    def canteen(self, canteen_id: int, *, menu_date: str | None = None) -> object: ...

    def buildings(self) -> object: ...

    def building_detail(self, path: str) -> object: ...

    def seat_availability(self) -> object: ...


class AnnyPublic(Protocol):
    def resources(
        self, *, query: str = "", page: int = 1, page_size: int = 25
    ) -> object: ...

    def resource(self, slug: str, *, visit_token: str | None = None) -> object: ...

    def start_intervals(
        self,
        *,
        resource_id: str,
        service_id: str,
        date: str,
        timezone: str = "Europe/Berlin",
    ) -> object: ...


class TimmsPublic(Protocol):
    def search(self, query: str, *, offset: int = 0, limit: int = 20) -> object: ...

    def item(self, item_id: str) -> object: ...

    def tree(
        self, *, node_id: str | None = None, node_path: str | None = None
    ) -> object: ...


class PublicClient(Protocol):
    alma: AlmaPublic
    anny: AnnyPublic
    campus: CampusPublic
    timms: TimmsPublic


PublicClientFactory = Callable[[], PublicClient]


def default_public_client_factory() -> PublicClientFactory:
    return cast(PublicClientFactory, TuebingenPublicClient)


async def public_call(
    factory: PublicClientFactory, operation: Callable[[PublicClient], object]
) -> object:
    client = factory()
    return await anyio.to_thread.run_sync(partial(operation, client))
