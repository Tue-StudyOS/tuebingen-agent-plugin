from __future__ import annotations

from typing import Annotated, Any

from mcp.server import MCPServer
from pydantic import Field

from tuebingen_plugin.campus_ui import CAMPUS_UI_META
from tuebingen_plugin.public_client import (
    NOAUTH,
    READ_ONLY,
    Limit,
    PublicClientFactory,
    default_public_client_factory,
    public_call,
)
from tuebingen_plugin.serialization import response_envelope, serialize
from tuebingen_plugin.url_safety import require_university_building_path

CAMPUS_TOOL_NAMES = (
    "public_canteen",
    "public_buildings",
    "public_building",
    "public_room_resources",
    "public_room_resource",
    "public_room_availability",
)
Page = Annotated[int, Field(ge=1)]


def filter_buildings(
    directory: object, *, query: str, area: str, limit: int
) -> dict[str, object]:
    payload = serialize(directory)
    if not isinstance(payload, dict):
        raise TypeError("Building directory must serialize to an object.")
    buildings = payload.get("buildings")
    if not isinstance(buildings, list):
        raise TypeError("Building directory must contain a buildings list.")

    query_key = query.strip().casefold()
    area_key = area.strip().casefold()
    matches: list[dict[str, object]] = []
    for building in buildings:
        if not isinstance(building, dict):
            raise TypeError("Building records must serialize to objects.")
        title = str(building.get("title") or "").casefold()
        area_label = str(building.get("area_label") or "").casefold()
        if query_key and query_key not in title:
            continue
        if area_key and area_key not in area_label:
            continue
        matches.append(building)
    return {**payload, "buildings": matches[:limit]}


def register_campus_tools(
    server: MCPServer[Any], *, client_factory: PublicClientFactory | None = None
) -> None:
    factory = client_factory or default_public_client_factory()

    @server.tool(
        name="public_canteen",
        title="Read one Tuebingen canteen",
        description=(
            "Read one published canteen location and its menu for an optional date."
        ),
        annotations=READ_ONLY,
        meta={**NOAUTH, **CAMPUS_UI_META},
        structured_output=True,
    )
    async def canteen(canteen_id: int, menu_date: str | None = None) -> dict[str, Any]:
        data = await public_call(
            factory,
            lambda client: client.campus.canteen(canteen_id, menu_date=menu_date),
        )
        return response_envelope("campus_public", data)

    @server.tool(
        name="public_buildings",
        title="Search University buildings",
        description="Search the official building directory by title and campus map area.",
        annotations=READ_ONLY,
        meta={**NOAUTH, **CAMPUS_UI_META},
        structured_output=True,
    )
    async def buildings(
        query: str = "", area: str = "", limit: Limit = 25
    ) -> dict[str, Any]:
        directory = await public_call(factory, lambda client: client.campus.buildings())
        data = filter_buildings(directory, query=query, area=area, limit=limit)
        return response_envelope("campus_public", data)

    @server.tool(
        name="public_building",
        title="Read one University building",
        description=(
            "Read official address, map, and coordinate details for one building path."
        ),
        annotations=READ_ONLY,
        meta={**NOAUTH, **CAMPUS_UI_META},
        structured_output=True,
    )
    async def building(path: str) -> dict[str, Any]:
        safe_path = require_university_building_path(path)
        data = await public_call(
            factory, lambda client: client.campus.building_detail(safe_path)
        )
        return response_envelope("campus_public", data)

    @server.tool(
        name="public_room_resources",
        title="Search public study rooms",
        description="Search publicly visible University Library room resources.",
        annotations=READ_ONLY,
        meta={**NOAUTH, **CAMPUS_UI_META},
        structured_output=True,
    )
    async def room_resources(
        query: str = "", page: Page = 1, page_size: Limit = 25
    ) -> dict[str, Any]:
        data = await public_call(
            factory,
            lambda client: client.anny.resources(
                query=query, page=page, page_size=page_size
            ),
        )
        return response_envelope("anny_public", data)

    @server.tool(
        name="public_room_resource",
        title="Read one public study room",
        description="Read details and services for one publicly visible room resource.",
        annotations=READ_ONLY,
        meta={**NOAUTH, **CAMPUS_UI_META},
        structured_output=True,
    )
    async def room_resource(slug: str) -> dict[str, Any]:
        data = await public_call(factory, lambda client: client.anny.resource(slug))
        return response_envelope("anny_public", data)

    @server.tool(
        name="public_room_availability",
        title="Read public room availability",
        description="Read published start intervals for one room service and date.",
        annotations=READ_ONLY,
        meta={**NOAUTH, **CAMPUS_UI_META},
        structured_output=True,
    )
    async def room_availability(
        resource_id: str,
        service_id: str,
        date: str,
        timezone: str = "Europe/Berlin",
    ) -> dict[str, Any]:
        data = await public_call(
            factory,
            lambda client: client.anny.start_intervals(
                resource_id=resource_id,
                service_id=service_id,
                date=date,
                timezone=timezone,
            ),
        )
        return response_envelope("anny_public", data)
