from __future__ import annotations

import json
from collections.abc import Awaitable, Callable
from typing import Any, Protocol, cast

from mcp.server import MCPServer
from mcp.types import CallToolResult, TextContent, ToolAnnotations

from tuebingen_plugin.errors import PluginError
from tuebingen_plugin.oauth_challenge import oauth_error_meta
from tuebingen_plugin.serialization import response_envelope

EXTENDED_ALMA_TOOL_NAMES = ("alma_course_catalog", "alma_study_planner")
ClientCall = Callable[[Callable[[object], object]], Awaitable[object]]


class ExtendedAlmaReadClient(Protocol):
    def fetch_course_catalog(self) -> object: ...

    def fetch_study_planner(self) -> object: ...


def register_extended_alma_tools(
    server: MCPServer[Any],
    *,
    client_call: ClientCall,
    oauth_challenge: str,
    meta: dict[str, Any],
    annotations: ToolAnnotations,
) -> None:
    @server.tool(name="alma_course_catalog", annotations=annotations, meta=meta)
    async def course_catalog() -> CallToolResult:
        """Read the linked Alma course-catalog tree."""
        return await _result(
            client_call(
                lambda value: cast(ExtendedAlmaReadClient, value).fetch_course_catalog()
            ),
            oauth_challenge,
        )

    @server.tool(name="alma_study_planner", annotations=annotations, meta=meta)
    async def study_planner() -> CallToolResult:
        """Read the linked Alma study planner and published module progress."""
        return await _result(
            client_call(
                lambda value: cast(ExtendedAlmaReadClient, value).fetch_study_planner()
            ),
            oauth_challenge,
        )


async def _result(operation: Awaitable[object], challenge: str) -> CallToolResult:
    try:
        payload = response_envelope("alma", await operation)
        return CallToolResult(
            content=[
                TextContent(type="text", text=json.dumps(payload, ensure_ascii=False))
            ],
            structured_content=payload,
        )
    except PluginError as error:
        return _failure(error, challenge)
    except Exception:
        return _failure(
            PluginError("upstream_unavailable", "Alma is temporarily unavailable."),
            challenge,
        )


def _failure(error: PluginError, challenge: str) -> CallToolResult:
    payload = error.as_dict()
    return CallToolResult(
        content=[TextContent(type="text", text=json.dumps(payload))],
        structured_content=payload,
        is_error=True,
        _meta=oauth_error_meta(error, oauth_challenge=challenge),
    )
