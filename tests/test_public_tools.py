from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pytest
from mcp.server import MCPServer

from tuebingen_plugin.campus_tools import CAMPUS_TOOL_NAMES
from tuebingen_plugin.campus_ui import CAMPUS_WIDGET_URI
from tuebingen_plugin.public_client import PublicClientFactory
from tuebingen_plugin.public_tools import PUBLIC_TOOL_NAMES, register_public_tools


@dataclass
class _Record:
    title: str
    credits: int | None = None


class _Alma:
    def search_modules(self, query: str, *, max_results: int) -> list[_Record]:
        return [_Record(title=query, credits=max_results)]

    def current_lectures(self, *, date: str | None, limit: int) -> list[dict[str, Any]]:
        return [{"date": date, "limit": limit}]


class _Campus:
    def events(self, *, query: str, limit: int) -> list[dict[str, Any]]:
        return [{"query": query, "limit": limit}]

    def canteens(self, *, menu_date: str | None) -> list[dict[str, Any]]:
        return [{"date": menu_date}]

    def seat_availability(self) -> list[dict[str, Any]]:
        return [{"free": 42}]


class _Timms:
    def search(self, query: str, *, offset: int, limit: int) -> list[dict[str, Any]]:
        return [{"query": query, "offset": offset, "limit": limit}]

    def item(self, item_id: str) -> list[dict[str, Any]]:
        return [{"item_id": item_id, "title": "Robotics recording"}]

    def tree(
        self, *, node_id: str | None = None, node_path: str | None = None
    ) -> list[dict[str, Any]]:
        return [{"node_id": node_id, "node_path": node_path}]


class _PublicClient:
    alma = _Alma()
    campus = _Campus()
    timms = _Timms()


@pytest.fixture
def server() -> MCPServer:
    instance = MCPServer("test")
    factory: PublicClientFactory = _PublicClient
    register_public_tools(instance, client_factory=factory)
    return instance


@pytest.mark.asyncio
async def test_registers_only_declared_anonymous_read_only_tools(server: MCPServer) -> None:
    tools = {tool.name: tool for tool in await server.list_tools()}

    assert set(tools) == set(PUBLIC_TOOL_NAMES)
    for name, tool in tools.items():
        assert tool.description
        assert tool.meta is not None
        assert tool.meta["securitySchemes"] == [{"type": "noauth"}]
        if name in CAMPUS_TOOL_NAMES:
            assert tool.meta["ui"] == {"resourceUri": CAMPUS_WIDGET_URI}
            assert tool.meta["openai/outputTemplate"] == CAMPUS_WIDGET_URI
        else:
            assert "ui" not in tool.meta
        assert tool.annotations is not None
        assert tool.annotations.read_only_hint is True
        assert tool.annotations.destructive_hint is False


@pytest.mark.asyncio
async def test_module_search_returns_serialized_source_envelope(server: MCPServer) -> None:
    result = await server.call_tool(
        "public_search_modules", {"query": "Machine Learning", "max_results": 3}
    )

    assert result.is_error is False
    payload = result.structured_content
    assert payload is not None
    assert payload["source_service"] == "alma_public"
    assert payload["data"] == [{"title": "Machine Learning", "credits": 3}]
    assert payload["retrieved_at"].endswith("Z")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("name", "arguments", "source", "expected"),
    [
        (
            "public_current_lectures",
            {"date": "2026-08-09", "limit": 2},
            "alma_public",
            {"date": "2026-08-09", "limit": 2},
        ),
        (
            "public_events",
            {"query": "AI", "limit": 5},
            "campus_public",
            {"query": "AI", "limit": 5},
        ),
        (
            "public_canteens",
            {"menu_date": "2026-08-10"},
            "campus_public",
            {"date": "2026-08-10"},
        ),
        ("public_seat_availability", {}, "campus_public", {"free": 42}),
        (
            "public_timms_search",
            {"query": "robotics", "offset": 2, "limit": 4},
            "timms_public",
            {"query": "robotics", "offset": 2, "limit": 4},
        ),
        (
            "public_timms_recording",
            {"item_id": "42"},
            "timms_public",
            {"item_id": "42", "title": "Robotics recording"},
        ),
        (
            "public_timms_browse",
            {"node_id": "7", "node_path": "1/7"},
            "timms_public",
            {"node_id": "7", "node_path": "1/7"},
        ),
    ],
)
async def test_public_tool_contracts(
    server: MCPServer,
    name: str,
    arguments: dict[str, Any],
    source: str,
    expected: dict[str, Any],
) -> None:
    result = await server.call_tool(name, arguments)

    assert result.is_error is False
    assert result.structured_content is not None
    assert result.structured_content["source_service"] == source
    assert result.structured_content["data"] == [expected]
