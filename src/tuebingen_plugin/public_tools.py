from __future__ import annotations

from collections.abc import Callable
from functools import partial
from typing import Annotated, Any, Protocol, cast

import anyio
from mcp.server import MCPServer
from mcp.types import ToolAnnotations
from pydantic import Field
from tue_api_wrapper.sdk.public import TuebingenPublicClient  # type: ignore[import-untyped]

from tuebingen_plugin.serialization import response_envelope

PUBLIC_TOOL_NAMES = (
    "public_search_modules",
    "public_current_lectures",
    "public_events",
    "public_canteens",
    "public_seat_availability",
    "public_timms_search",
    "public_timms_recording",
    "public_timms_browse",
)

_NOAUTH = {"securitySchemes": [{"type": "noauth"}]}
_READ_ONLY = ToolAnnotations(
    read_only_hint=True,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=True,
)
Limit = Annotated[int, Field(ge=1, le=100)]


class _AlmaPublic(Protocol):
    def search_modules(self, query: str, *, max_results: int = 20) -> object: ...

    def current_lectures(
        self, *, date: str | None = None, limit: int | None = 20
    ) -> object: ...


class _CampusPublic(Protocol):
    def events(self, *, query: str = "", limit: int = 24) -> object: ...

    def canteens(self, *, menu_date: str | None = None) -> object: ...

    def seat_availability(self) -> object: ...


class _TimmsPublic(Protocol):
    def search(self, query: str, *, offset: int = 0, limit: int = 20) -> object: ...

    def fetch_item(self, item_id: str) -> object: ...

    def fetch_tree(
        self, *, node_id: str | None = None, node_path: str | None = None
    ) -> object: ...


class PublicClient(Protocol):
    alma: _AlmaPublic
    campus: _CampusPublic
    timms: _TimmsPublic


PublicClientFactory = Callable[[], PublicClient]


async def _call(
    factory: PublicClientFactory, operation: Callable[[PublicClient], object]
) -> object:
    client = factory()
    return await anyio.to_thread.run_sync(partial(operation, client))


def register_public_tools(
    server: MCPServer[Any],
    *,
    client_factory: PublicClientFactory | None = None,
) -> None:
    factory = client_factory or cast(PublicClientFactory, TuebingenPublicClient)

    @server.tool(
        name="public_search_modules",
        title="Search public module catalogue",
        description="Search public University of Tuebingen module records.",
        annotations=_READ_ONLY,
        meta=_NOAUTH,
        structured_output=True,
    )
    async def search_modules(query: str, max_results: Limit = 20) -> dict[str, Any]:
        """Search public module records by title or keyword; no account is required."""
        data = await _call(
            factory,
            lambda client: client.alma.search_modules(query, max_results=max_results),
        )
        return response_envelope("alma_public", data)

    @server.tool(
        name="public_current_lectures",
        annotations=_READ_ONLY,
        meta=_NOAUTH,
        structured_output=True,
    )
    async def current_lectures(
        date: str | None = None, limit: Limit = 20
    ) -> dict[str, Any]:
        """List publicly scheduled lectures for a date; no account is required."""
        data = await _call(
            factory, lambda client: client.alma.current_lectures(date=date, limit=limit)
        )
        return response_envelope("alma_public", data)

    @server.tool(
        name="public_events", annotations=_READ_ONLY, meta=_NOAUTH, structured_output=True
    )
    async def events(query: str = "", limit: Limit = 24) -> dict[str, Any]:
        """Search public campus events by keyword; no account is required."""
        data = await _call(
            factory, lambda client: client.campus.events(query=query, limit=limit)
        )
        return response_envelope("campus_public", data)

    @server.tool(
        name="public_canteens", annotations=_READ_ONLY, meta=_NOAUTH, structured_output=True
    )
    async def canteens(menu_date: str | None = None) -> dict[str, Any]:
        """Read published Tuebingen canteen menus for a date."""
        data = await _call(
            factory, lambda client: client.campus.canteens(menu_date=menu_date)
        )
        return response_envelope("campus_public", data)

    @server.tool(
        name="public_seat_availability",
        annotations=_READ_ONLY,
        meta=_NOAUTH,
        structured_output=True,
    )
    async def seat_availability() -> dict[str, Any]:
        """Read currently published study-space seat availability."""
        data = await _call(factory, lambda client: client.campus.seat_availability())
        return response_envelope("campus_public", data)

    @server.tool(
        name="public_timms_search",
        annotations=_READ_ONLY,
        meta=_NOAUTH,
        structured_output=True,
    )
    async def timms_search(
        query: str, offset: int = 0, limit: Limit = 20
    ) -> dict[str, Any]:
        """Search public TIMMS lecture recordings by keyword."""
        data = await _call(
            factory, lambda client: client.timms.search(query, offset=offset, limit=limit)
        )
        return response_envelope("timms_public", data)

    @server.tool(
        name="public_timms_recording",
        annotations=_READ_ONLY,
        meta=_NOAUTH,
        structured_output=True,
    )
    async def timms_recording(item_id: str) -> dict[str, Any]:
        """Read metadata and playback information for one public TIMMS recording."""
        data = await _call(factory, lambda client: client.timms.fetch_item(item_id))
        return response_envelope("timms_public", data)

    @server.tool(
        name="public_timms_browse",
        annotations=_READ_ONLY,
        meta=_NOAUTH,
        structured_output=True,
    )
    async def timms_browse(
        node_id: str | None = None, node_path: str | None = None
    ) -> dict[str, Any]:
        """Browse the public TIMMS collection tree, optionally opening one node."""
        data = await _call(
            factory,
            lambda client: client.timms.fetch_tree(node_id=node_id, node_path=node_path),
        )
        return response_envelope("timms_public", data)
