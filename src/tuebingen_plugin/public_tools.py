from __future__ import annotations

from typing import Any

from mcp.server import MCPServer

from tuebingen_plugin.campus_tools import CAMPUS_TOOL_NAMES, register_campus_tools
from tuebingen_plugin.campus_ui import CAMPUS_UI_META
from tuebingen_plugin.discovery_tools import (
    DiscoveryServiceFactory,
    register_public_discovery_tool,
)
from tuebingen_plugin.public_catalog_tools import (
    CATALOG_TOOL_NAMES,
    register_public_catalog_tools,
)
from tuebingen_plugin.public_client import (
    NOAUTH,
    READ_ONLY,
    Limit,
    PublicClientFactory,
    default_public_client_factory,
    public_call,
)
from tuebingen_plugin.public_media_tools import (
    MEDIA_TOOL_NAMES,
    register_public_media_tools,
)
from tuebingen_plugin.public_room_schedule_tools import (
    ROOM_SCHEDULE_TOOL_NAMES,
    register_public_room_schedule_tools,
)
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
    "public_course_discovery",
    *CAMPUS_TOOL_NAMES,
    *CATALOG_TOOL_NAMES,
    *ROOM_SCHEDULE_TOOL_NAMES,
    *MEDIA_TOOL_NAMES,
)
_META = {**NOAUTH, **CAMPUS_UI_META}


def register_public_tools(
    server: MCPServer[Any],
    *,
    client_factory: PublicClientFactory | None = None,
    discovery_service_factory: DiscoveryServiceFactory | None = None,
) -> None:
    factory = client_factory or default_public_client_factory()
    register_campus_tools(server, client_factory=factory)
    register_public_catalog_tools(server, client_factory=factory)
    register_public_room_schedule_tools(server, client_factory=factory)
    register_public_media_tools(server, client_factory=factory)
    if discovery_service_factory is None:
        register_public_discovery_tool(server)
    else:
        register_public_discovery_tool(server, service_factory=discovery_service_factory)

    @server.tool(
        name="public_search_modules",
        title="Search public module catalogue",
        description="Search public University of Tuebingen module records.",
        annotations=READ_ONLY,
        meta=_META,
        structured_output=True,
    )
    async def search_modules(query: str, max_results: Limit = 20) -> dict[str, Any]:
        """Search public module records by title or keyword; no account is required."""
        data = await public_call(
            factory,
            lambda client: client.alma.search_modules(query, max_results=max_results),
        )
        return response_envelope("alma_public", data)

    @server.tool(
        name="public_current_lectures",
        annotations=READ_ONLY,
        meta=_META,
        structured_output=True,
    )
    async def current_lectures(
        date: str | None = None, limit: Limit = 20
    ) -> dict[str, Any]:
        """List publicly scheduled lectures for a date; no account is required."""
        data = await public_call(
            factory, lambda client: client.alma.current_lectures(date=date, limit=limit)
        )
        return response_envelope("alma_public", data)

    @server.tool(
        name="public_events", annotations=READ_ONLY, meta=_META, structured_output=True
    )
    async def events(query: str = "", limit: Limit = 24) -> dict[str, Any]:
        """Search public campus events by keyword; no account is required."""
        data = await public_call(
            factory, lambda client: client.campus.events(query=query, limit=limit)
        )
        return response_envelope("campus_public", data)

    @server.tool(
        name="public_canteens", annotations=READ_ONLY, meta=_META, structured_output=True
    )
    async def canteens(menu_date: str | None = None) -> dict[str, Any]:
        """Read published Tuebingen canteen menus for a date."""
        data = await public_call(
            factory, lambda client: client.campus.canteens(menu_date=menu_date)
        )
        return response_envelope("campus_public", data)

    @server.tool(
        name="public_seat_availability",
        annotations=READ_ONLY,
        meta=_META,
        structured_output=True,
    )
    async def seat_availability() -> dict[str, Any]:
        """Read currently published study-space seat availability."""
        data = await public_call(factory, lambda client: client.campus.seat_availability())
        return response_envelope("campus_public", data)

    @server.tool(
        name="public_timms_search",
        annotations=READ_ONLY,
        meta=_META,
        structured_output=True,
    )
    async def timms_search(
        query: str, offset: int = 0, limit: Limit = 20
    ) -> dict[str, Any]:
        """Search public TIMMS lecture recordings by keyword."""
        data = await public_call(
            factory, lambda client: client.timms.search(query, offset=offset, limit=limit)
        )
        return response_envelope("timms_public", data)

    @server.tool(
        name="public_timms_recording",
        annotations=READ_ONLY,
        meta=_META,
        structured_output=True,
    )
    async def timms_recording(item_id: str) -> dict[str, Any]:
        """Read metadata and playback information for one public TIMMS recording."""
        data = await public_call(factory, lambda client: client.timms.item(item_id))
        return response_envelope("timms_public", data)

    @server.tool(
        name="public_timms_browse",
        annotations=READ_ONLY,
        meta=_META,
        structured_output=True,
    )
    async def timms_browse(
        node_id: str | None = None, node_path: str | None = None
    ) -> dict[str, Any]:
        """Browse the public TIMMS collection tree, optionally opening one node."""
        data = await public_call(
            factory,
            lambda client: client.timms.tree(node_id=node_id, node_path=node_path),
        )
        return response_envelope("timms_public", data)
