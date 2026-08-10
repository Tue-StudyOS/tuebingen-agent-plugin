from __future__ import annotations

from collections.abc import Callable
from functools import partial
from typing import Annotated, Any, Protocol, cast

import anyio
from mcp.server import MCPServer
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.provider import AccessToken
from mcp.types import CallToolResult, ToolAnnotations
from pydantic import AnyHttpUrl, Field
from tue_api_wrapper.course_discovery_models import (  # type: ignore[import-untyped]
    CourseDiscoveryFilters,
)
from tue_api_wrapper.course_discovery_service import (  # type: ignore[import-untyped]
    CourseDiscoveryService,
)

from tuebingen_plugin.campus_ui import CAMPUS_UI_META
from tuebingen_plugin.discovery_projection import safe_discovery_result
from tuebingen_plugin.public_client import NOAUTH
from tuebingen_plugin.read_service import ConnectedReadService
from tuebingen_plugin.serialization import response_envelope
from tuebingen_plugin.sessions import AlmaSessionRegistry

DISCOVERY_TOOL_NAMES = (
    "public_course_discovery",
    "alma_course_discovery",
    "ilias_course_discovery",
    "moodle_course_discovery",
)
Query = Annotated[str, Field(max_length=500)]
Limit = Annotated[int, Field(ge=1, le=50)]
TokenProvider = Callable[[], AccessToken | None]
_DEFAULT_BASE_URL = AnyHttpUrl("https://plugin.example")
_READ_ONLY = ToolAnnotations(
    read_only_hint=True,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=False,
)


class DiscoveryService(Protocol):
    def search(self, query: str, **kwargs: object) -> object: ...


DiscoveryServiceFactory = Callable[..., DiscoveryService]


def default_discovery_service_factory(**kwargs: object) -> DiscoveryService:
    return cast(DiscoveryService, CourseDiscoveryService(**kwargs))


def register_public_discovery_tool(
    server: MCPServer[Any],
    *,
    service_factory: DiscoveryServiceFactory = default_discovery_service_factory,
) -> None:
    @server.tool(
        name="public_course_discovery",
        title="Discover University courses",
        description="Search public University of Tuebingen module and course records.",
        annotations=_READ_ONLY,
        meta={**NOAUTH, **CAMPUS_UI_META},
        structured_output=True,
    )
    async def public_course_discovery(
        query: Query = "", limit: Limit = 20
    ) -> dict[str, Any]:
        data = await anyio.to_thread.run_sync(
            partial(
                _search,
                service_factory,
                query=query,
                source="alma",
                client=None,
                include_private=False,
                limit=limit,
            )
        )
        return response_envelope("course_discovery_public", data)


def register_private_discovery_tools(
    server: MCPServer[Any],
    *,
    alma_sessions: AlmaSessionRegistry,
    ilias_sessions: AlmaSessionRegistry,
    moodle_sessions: AlmaSessionRegistry,
    service_factory: DiscoveryServiceFactory = default_discovery_service_factory,
    token_provider: TokenProvider = get_access_token,
    public_base_url: AnyHttpUrl = _DEFAULT_BASE_URL,
) -> None:
    alma = _service("alma", alma_sessions, token_provider, public_base_url)
    ilias = _service("ilias", ilias_sessions, token_provider, public_base_url)
    moodle = _service("moodle", moodle_sessions, token_provider, public_base_url)

    @server.tool(
        name="alma_course_discovery",
        annotations=_READ_ONLY,
        meta=_private_meta("alma"),
    )
    async def alma_course_discovery(query: Query = "", limit: Limit = 20) -> CallToolResult:
        """Search Alma catalogue records and the connected user's Alma courses."""
        return await alma.call(
            lambda client: _search_private(service_factory, "alma", client, query, limit)
        )

    @server.tool(
        name="ilias_course_discovery",
        annotations=_READ_ONLY,
        meta=_private_meta("ilias"),
    )
    async def ilias_course_discovery(
        query: Query = "", limit: Limit = 20
    ) -> CallToolResult:
        """Search only the connected user's ILIAS memberships."""
        return await ilias.call(
            lambda client: _search_private(service_factory, "ilias", client, query, limit)
        )

    @server.tool(
        name="moodle_course_discovery",
        annotations=_READ_ONLY,
        meta=_private_meta("moodle"),
    )
    async def moodle_course_discovery(
        query: Query = "", limit: Limit = 20
    ) -> CallToolResult:
        """Search only the connected user's Moodle courses."""
        return await moodle.call(
            lambda client: _search_private(service_factory, "moodle", client, query, limit)
        )


def _service(
    source: str,
    sessions: AlmaSessionRegistry,
    token_provider: TokenProvider,
    public_base_url: AnyHttpUrl,
) -> ConnectedReadService:
    return ConnectedReadService(
        name=f"{source}_discovery",
        scope=f"{source}:read",
        sessions=sessions,
        token_provider=token_provider,
        public_base_url=public_base_url,
    )


def _search_private(
    factory: DiscoveryServiceFactory,
    source: str,
    client: object,
    query: str,
    limit: int,
) -> list[dict[str, object]]:
    return _search(
        factory,
        query=query,
        source=source,
        client=client,
        include_private=True,
        limit=limit,
    )


def _search(
    factory: DiscoveryServiceFactory,
    *,
    query: str,
    source: str,
    client: object | None,
    include_private: bool,
    limit: int,
) -> list[dict[str, object]]:
    loaders: dict[str, object] = {
        "alma_loader": (
            (lambda: client) if source == "alma" and client is not None else None
        ),
        "ilias_loader": (
            (lambda: client) if source == "ilias" and client is not None else None
        ),
        "moodle_loader": (
            (lambda: client) if source == "moodle" and client is not None else None
        ),
    }
    service = factory(**loaders, persist_cache=False)
    response = service.search(
        query,
        filters=CourseDiscoveryFilters(sources=(source,)),
        include_private=include_private,
        limit=limit,
    )
    results = getattr(response, "results", ())
    return [safe_discovery_result(item) for item in results]


def _private_meta(source: str) -> dict[str, object]:
    return {
        "securitySchemes": [{"type": "oauth2", "scopes": [f"{source}:read"]}],
        **CAMPUS_UI_META,
    }
