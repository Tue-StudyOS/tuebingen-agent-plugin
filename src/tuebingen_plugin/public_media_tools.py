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
    public_call,
)
from tuebingen_plugin.serialization import response_envelope

MEDIA_TOOL_NAMES = (
    "public_timms_suggest",
    "public_timms_streams",
    "public_praxis_filters",
    "public_praxis_search",
    "public_praxis_project",
    "public_praxis_subscription_types",
)
_META = {**NOAUTH, **CAMPUS_UI_META}
Page = Annotated[int, Field(ge=0, le=10_000)]


def register_public_media_tools(
    server: MCPServer[Any], *, client_factory: PublicClientFactory
) -> None:
    @server.tool(name="public_timms_suggest", annotations=READ_ONLY, meta=_META)
    async def timms_suggest(term: str, limit: Limit = 8) -> dict[str, Any]:
        """Suggest public TIMMS search terms."""
        data = await public_call(
            client_factory, lambda client: client.timms.suggest(term, limit=limit)
        )
        return response_envelope("timms_public", data)

    @server.tool(name="public_timms_streams", annotations=READ_ONLY, meta=_META)
    async def timms_streams(item_id: str) -> dict[str, Any]:
        """Read public playback variants for one TIMMS recording."""
        data = await public_call(
            client_factory, lambda client: client.timms.streams(item_id)
        )
        return response_envelope("timms_public", data)

    @server.tool(name="public_praxis_filters", annotations=READ_ONLY, meta=_META)
    async def praxis_filters() -> dict[str, Any]:
        """Read public Praxisportal project-search filters."""
        data = await public_call(
            client_factory, lambda client: client.praxisportal.filters()
        )
        return response_envelope("praxisportal_public", data)

    @server.tool(name="public_praxis_search", annotations=READ_ONLY, meta=_META)
    async def praxis_search(
        query: str = "", page: Page = 0, per_page: Limit = 20
    ) -> dict[str, Any]:
        """Search public Praxisportal projects and opportunities."""
        data = await public_call(
            client_factory,
            lambda client: client.praxisportal.search(
                query=query, page=page, per_page=per_page
            ),
        )
        return response_envelope("praxisportal_public", data)

    @server.tool(name="public_praxis_project", annotations=READ_ONLY, meta=_META)
    async def praxis_project(project_id: int) -> dict[str, Any]:
        """Read one public Praxisportal project."""
        data = await public_call(
            client_factory, lambda client: client.praxisportal.project(project_id)
        )
        return response_envelope("praxisportal_public", data)

    @server.tool(name="public_praxis_subscription_types", annotations=READ_ONLY, meta=_META)
    async def praxis_subscription_types() -> dict[str, Any]:
        """Read public Praxisportal subscription type metadata."""
        data = await public_call(
            client_factory, lambda client: client.praxisportal.subscription_types()
        )
        return response_envelope("praxisportal_public", data)
