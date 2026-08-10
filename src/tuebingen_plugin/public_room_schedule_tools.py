from __future__ import annotations

from typing import Any

from mcp.server import MCPServer

from tuebingen_plugin.campus_ui import CAMPUS_UI_META
from tuebingen_plugin.public_client import (
    NOAUTH,
    READ_ONLY,
    PublicClientFactory,
    public_call,
)
from tuebingen_plugin.serialization import response_envelope

ROOM_SCHEDULE_TOOL_NAMES = (
    "public_room_service",
    "public_room_end_intervals",
    "public_room_start_dates",
    "public_room_availability_periods",
    "public_room_calendar",
)
_META = {**NOAUTH, **CAMPUS_UI_META}


def register_public_room_schedule_tools(
    server: MCPServer[Any], *, client_factory: PublicClientFactory
) -> None:
    @server.tool(name="public_room_service", annotations=READ_ONLY, meta=_META)
    async def room_service(
        resource_id: str, service_id: str, timezone: str = "Europe/Berlin"
    ) -> dict[str, Any]:
        """Read public duration and availability rules for one room service."""
        data = await public_call(
            client_factory,
            lambda client: client.anny.service_configuration(
                resource_id=resource_id, service_id=service_id, timezone=timezone
            ),
        )
        return response_envelope("anny_public", data)

    @server.tool(name="public_room_end_intervals", annotations=READ_ONLY, meta=_META)
    async def room_end_intervals(
        resource_id: str,
        service_id: str,
        date_time: str,
        timezone: str = "Europe/Berlin",
    ) -> dict[str, Any]:
        """Read valid public end times for a selected room start time."""
        data = await public_call(
            client_factory,
            lambda client: client.anny.end_intervals(
                resource_id=resource_id,
                service_id=service_id,
                date_time=date_time,
                timezone=timezone,
            ),
        )
        return response_envelope("anny_public", data)

    @server.tool(name="public_room_start_dates", annotations=READ_ONLY, meta=_META)
    async def room_start_dates(
        resource_id: str,
        service_id: str,
        start_date: str,
        end_date: str,
        timezone: str = "Europe/Berlin",
    ) -> dict[str, Any]:
        """Read dates on which a room service has public availability."""
        data = await public_call(
            client_factory,
            lambda client: client.anny.start_dates(
                resource_id=resource_id,
                service_id=service_id,
                start_date=start_date,
                end_date=end_date,
                timezone=timezone,
            ),
        )
        return response_envelope("anny_public", data)

    @server.tool(name="public_room_availability_periods", annotations=READ_ONLY, meta=_META)
    async def room_availability_periods(
        resource_id: str,
        start_date: str,
        end_date: str,
        timezone: str = "Europe/Berlin",
    ) -> dict[str, Any]:
        """Read published availability periods for one room."""
        data = await public_call(
            client_factory,
            lambda client: client.anny.availability_periods(
                resource_id=resource_id,
                start_date=start_date,
                end_date=end_date,
                timezone=timezone,
            ),
        )
        return response_envelope("anny_public", data)

    @server.tool(name="public_room_calendar", annotations=READ_ONLY, meta=_META)
    async def room_calendar(
        resource_id: str,
        start_date: str,
        end_date: str,
        timezone: str = "Europe/Berlin",
    ) -> dict[str, Any]:
        """Read the published room calendar for a date range."""
        data = await public_call(
            client_factory,
            lambda client: client.anny.calendar(
                resource_id=resource_id,
                start_date=start_date,
                end_date=end_date,
                timezone=timezone,
            ),
        )
        return response_envelope("anny_public", data)
