from __future__ import annotations

from typing import Any

from mcp.server import MCPServer

from tuebingen_plugin.campus_ui import CAMPUS_UI_META
from tuebingen_plugin.public_client import (
    NOAUTH,
    READ_ONLY,
    Limit,
    PublicClientFactory,
    public_call,
)
from tuebingen_plugin.serialization import response_envelope
from tuebingen_plugin.url_safety import require_alma_url

CATALOG_TOOL_NAMES = (
    "public_module_filters",
    "public_module_detail",
    "public_fitness_courses",
    "public_fitness_offer",
    "public_gym_occupancy",
    "public_kuf_occupancy",
    "public_directory_search",
    "public_talks",
    "public_talk",
)
_META = {**NOAUTH, **CAMPUS_UI_META}


def register_public_catalog_tools(
    server: MCPServer[Any], *, client_factory: PublicClientFactory
) -> None:
    @server.tool(name="public_module_filters", annotations=READ_ONLY, meta=_META)
    async def module_filters() -> dict[str, Any]:
        """Read available public Alma module-search filters."""
        data = await public_call(
            client_factory, lambda client: client.alma.module_search_filters()
        )
        return response_envelope("alma_public", data)

    @server.tool(name="public_module_detail", annotations=READ_ONLY, meta=_META)
    async def module_detail(detail_url: str) -> dict[str, Any]:
        """Read one module URL returned by the public Alma catalogue."""
        safe_url = require_alma_url(detail_url)
        data = await public_call(
            client_factory, lambda client: client.alma.module_detail(safe_url)
        )
        return response_envelope("alma_public", data)

    @server.tool(name="public_fitness_courses", annotations=READ_ONLY, meta=_META)
    async def fitness_courses(
        query: str = "",
        area: str | None = None,
        include_unavailable: bool = False,
        limit: Limit = 50,
    ) -> dict[str, Any]:
        """Search published University sports and fitness courses."""
        data = await public_call(
            client_factory,
            lambda client: client.campus.fitness_courses(
                query=query,
                area=area,
                include_unavailable=include_unavailable,
                limit=limit,
            ),
        )
        return response_envelope("campus_public", data)

    @server.tool(name="public_fitness_offer", annotations=READ_ONLY, meta=_META)
    async def fitness_offer(title: str) -> dict[str, Any]:
        """Read one published sports offer by its exact title."""
        data = await public_call(
            client_factory, lambda client: client.campus.fitness_offer(title)
        )
        return response_envelope("campus_public", data)

    @server.tool(name="public_gym_occupancy", annotations=READ_ONLY, meta=_META)
    async def gym_occupancy() -> dict[str, Any]:
        """Read the current published university gym occupancy."""
        data = await public_call(
            client_factory, lambda client: client.campus.gym_occupancy()
        )
        return response_envelope("campus_public", data)

    @server.tool(name="public_kuf_occupancy", annotations=READ_ONLY, meta=_META)
    async def kuf_occupancy() -> dict[str, Any]:
        """Read the current published KUF training occupancy."""
        data = await public_call(
            client_factory, lambda client: client.campus.kuf_occupancy()
        )
        return response_envelope("campus_public", data)

    @server.tool(name="public_directory_search", annotations=READ_ONLY, meta=_META)
    async def directory_search(query: str) -> dict[str, Any]:
        """Search the public University people and office directory."""
        data = await public_call(
            client_factory, lambda client: client.directory.search(query)
        )
        return response_envelope("directory_public", data)

    @server.tool(
        name="public_talks",
        title="Discover Tuebingen Talks",
        annotations=READ_ONLY,
        meta=_META,
    )
    async def talks(query: str = "", limit: Limit = 16) -> dict[str, Any]:
        """Search public University talks and research events."""
        data = await public_call(
            client_factory,
            lambda client: client.talks.search(query=query, limit=limit),
        )
        return response_envelope("talks_public", data)

    @server.tool(
        name="public_talk",
        title="Read a Tuebingen Talk",
        annotations=READ_ONLY,
        meta=_META,
    )
    async def talk(talk_id: int) -> dict[str, Any]:
        """Read one public University talk by identifier."""
        data = await public_call(client_factory, lambda client: client.talks.item(talk_id))
        return response_envelope("talks_public", data)
