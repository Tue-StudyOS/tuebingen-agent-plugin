from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pytest
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from tuebingen_plugin.campus_tools import CAMPUS_TOOL_NAMES, register_campus_tools
from tuebingen_plugin.campus_ui import CAMPUS_WIDGET_URI


@dataclass
class _Building:
    title: str
    path: str
    url: str
    area_label: str | None


@dataclass
class _Directory:
    source_url: str
    area_links: list[dict[str, str]] = field(default_factory=list)
    buildings: list[_Building] = field(default_factory=list)


class _Campus:
    def canteen(self, canteen_id: int, *, menu_date: str | None) -> dict[str, Any]:
        return {"canteen_id": str(canteen_id), "menu_date": menu_date}

    def buildings(self) -> _Directory:
        return _Directory(
            source_url="https://uni.example/buildings",
            area_links=[
                {
                    "label": "Morgenstelle",
                    "path": "/map-a",
                    "url": "https://uni.example/map-a",
                }
            ],
            buildings=[
                _Building(
                    "Auf der Morgenstelle 16",
                    "/morgen-16",
                    "https://uni.example/morgen-16",
                    "Karte A",
                ),
                _Building(
                    "Kupferbau", "/kupferbau", "https://uni.example/kupferbau", "Karte B"
                ),
                _Building(
                    "Morgenstelle 28",
                    "/morgen-28",
                    "https://uni.example/morgen-28",
                    "Karte A",
                ),
            ],
        )

    def building_detail(self, path: str) -> dict[str, Any]:
        return {"path": path, "latitude": 48.53, "longitude": 9.04}


class _Anny:
    def resources(self, *, query: str, page: int, page_size: int) -> dict[str, Any]:
        return {"query": query, "page": page, "page_size": page_size}

    def resource(self, slug: str, *, visit_token: str | None = None) -> dict[str, Any]:
        return {"slug": slug, "visit_token": visit_token}

    def start_intervals(
        self,
        *,
        resource_id: str,
        service_id: str,
        date: str,
        timezone: str,
    ) -> list[dict[str, Any]]:
        return [
            {
                "resource_id": resource_id,
                "service_id": service_id,
                "date": date,
                "timezone": timezone,
                "available": True,
            }
        ]


class _PublicClient:
    campus = _Campus()
    anny = _Anny()


@pytest.fixture
def server() -> MCPServer:
    instance = MCPServer("campus-test")
    register_campus_tools(instance, client_factory=_PublicClient)
    return instance


@pytest.mark.asyncio
async def test_registers_declared_anonymous_read_only_tools(server: MCPServer) -> None:
    tools = {tool.name: tool for tool in await server.list_tools()}

    assert set(tools) == set(CAMPUS_TOOL_NAMES)
    for tool in tools.values():
        assert tool.meta == {
            "securitySchemes": [{"type": "noauth"}],
            "ui": {"resourceUri": CAMPUS_WIDGET_URI},
            "openai/outputTemplate": CAMPUS_WIDGET_URI,
        }
        assert tool.annotations is not None
        assert tool.annotations.read_only_hint is True
        assert tool.annotations.destructive_hint is False


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("name", "arguments", "source", "expected"),
    [
        (
            "public_canteen",
            {"canteen_id": 611, "menu_date": "2026-08-10"},
            "campus_public",
            {"canteen_id": "611", "menu_date": "2026-08-10"},
        ),
        (
            "public_building",
            {"path": "/morgen-16"},
            "campus_public",
            {"path": "/morgen-16", "latitude": 48.53, "longitude": 9.04},
        ),
        (
            "public_room_resources",
            {"query": "cube", "page": 2, "page_size": 10},
            "anny_public",
            {"query": "cube", "page": 2, "page_size": 10},
        ),
        (
            "public_room_resource",
            {"slug": "cube-ammerbau"},
            "anny_public",
            {"slug": "cube-ammerbau", "visit_token": None},
        ),
    ],
)
async def test_detail_tools_forward_exact_arguments(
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
    assert result.structured_content["data"] == expected


@pytest.mark.asyncio
async def test_building_search_filters_title_and_area_then_limits(
    server: MCPServer,
) -> None:
    result = await server.call_tool(
        "public_buildings", {"query": "morgen", "area": "karte a", "limit": 1}
    )

    assert result.is_error is False
    assert result.structured_content is not None
    payload = result.structured_content["data"]
    assert payload["source_url"] == "https://uni.example/buildings"
    assert payload["area_links"] == [
        {"label": "Morgenstelle", "path": "/map-a", "url": "https://uni.example/map-a"}
    ]
    assert payload["buildings"] == [
        {
            "title": "Auf der Morgenstelle 16",
            "path": "/morgen-16",
            "url": "https://uni.example/morgen-16",
            "area_label": "Karte A",
        }
    ]


@pytest.mark.asyncio
async def test_room_availability_forwards_timezone(server: MCPServer) -> None:
    result = await server.call_tool(
        "public_room_availability",
        {
            "resource_id": "112141",
            "service_id": "7880",
            "date": "2026-08-11",
            "timezone": "Europe/Berlin",
        },
    )

    assert result.is_error is False
    assert result.structured_content is not None
    assert result.structured_content["data"] == [
        {
            "resource_id": "112141",
            "service_id": "7880",
            "date": "2026-08-11",
            "timezone": "Europe/Berlin",
            "available": True,
        }
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "path",
    [
        "https://example.com/private",
        "//169.254.169.254/latest/meta-data",
        "http://127.0.0.1/admin",
    ],
)
async def test_building_detail_rejects_cross_origin_paths(
    server: MCPServer, path: str
) -> None:
    with pytest.raises(ToolError, match="relative building path"):
        await server.call_tool("public_building", {"path": path})
