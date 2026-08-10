from __future__ import annotations

from typing import Any

import pytest
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from tuebingen_plugin.campus_ui import CAMPUS_WIDGET_URI
from tuebingen_plugin.public_tools import PUBLIC_TOOL_NAMES, register_public_tools


class _Service:
    def __getattr__(self, name: str) -> Any:
        def call(*args: object, **kwargs: object) -> dict[str, object]:
            return {"method": name, "args": list(args), "kwargs": kwargs}

        return call


class _Client:
    alma = _Service()
    anny = _Service()
    campus = _Service()
    directory = _Service()
    timms = _Service()
    talks = _Service()
    praxisportal = _Service()


@pytest.fixture
def server() -> MCPServer:
    instance = MCPServer("extended-public")
    register_public_tools(instance, client_factory=_Client)
    return instance


@pytest.mark.asyncio
async def test_all_public_reads_have_inline_visualization(server: MCPServer) -> None:
    tools = {tool.name: tool for tool in await server.list_tools()}

    assert len(tools) == 35
    assert set(tools) == set(PUBLIC_TOOL_NAMES)
    for tool in tools.values():
        assert tool.meta is not None
        assert tool.meta["ui"] == {"resourceUri": CAMPUS_WIDGET_URI}
        assert tool.meta["openai/outputTemplate"] == CAMPUS_WIDGET_URI
    assert tools["public_talks"].title == "Discover Tuebingen Talks"
    assert tools["public_talk"].title == "Read a Tuebingen Talk"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("name", "arguments", "source", "method"),
    [
        ("public_module_filters", {}, "alma_public", "module_search_filters"),
        (
            "public_module_detail",
            {"detail_url": "https://alma.uni-tuebingen.de/module/42"},
            "alma_public",
            "module_detail",
        ),
        (
            "public_room_service",
            {"resource_id": "1", "service_id": "2"},
            "anny_public",
            "service_configuration",
        ),
        (
            "public_room_end_intervals",
            {
                "resource_id": "1",
                "service_id": "2",
                "date_time": "2026-08-11T10:00:00+02:00",
            },
            "anny_public",
            "end_intervals",
        ),
        (
            "public_room_start_dates",
            {
                "resource_id": "1",
                "service_id": "2",
                "start_date": "2026-08-11",
                "end_date": "2026-08-18",
            },
            "anny_public",
            "start_dates",
        ),
        (
            "public_room_availability_periods",
            {
                "resource_id": "1",
                "start_date": "2026-08-11",
                "end_date": "2026-08-18",
            },
            "anny_public",
            "availability_periods",
        ),
        (
            "public_room_calendar",
            {
                "resource_id": "1",
                "start_date": "2026-08-11",
                "end_date": "2026-08-18",
            },
            "anny_public",
            "calendar",
        ),
        (
            "public_fitness_courses",
            {"query": "yoga", "area": "WHO", "limit": 5},
            "campus_public",
            "fitness_courses",
        ),
        (
            "public_fitness_offer",
            {"title": "Morning Yoga"},
            "campus_public",
            "fitness_offer",
        ),
        ("public_gym_occupancy", {}, "campus_public", "gym_occupancy"),
        ("public_kuf_occupancy", {}, "campus_public", "kuf_occupancy"),
        (
            "public_directory_search",
            {"query": "Ada Lovelace"},
            "directory_public",
            "search",
        ),
        (
            "public_timms_suggest",
            {"term": "machine", "limit": 4},
            "timms_public",
            "suggest",
        ),
        (
            "public_timms_streams",
            {"item_id": "42"},
            "timms_public",
            "streams",
        ),
        (
            "public_talks",
            {"query": "AI", "limit": 4},
            "talks_public",
            "search",
        ),
        ("public_talk", {"talk_id": 42}, "talks_public", "item"),
        ("public_praxis_filters", {}, "praxisportal_public", "filters"),
        (
            "public_praxis_search",
            {"query": "robotics", "page": 1, "per_page": 4},
            "praxisportal_public",
            "search",
        ),
        (
            "public_praxis_project",
            {"project_id": 42},
            "praxisportal_public",
            "project",
        ),
        (
            "public_praxis_subscription_types",
            {},
            "praxisportal_public",
            "subscription_types",
        ),
    ],
)
async def test_extended_public_read_contracts(
    server: MCPServer,
    name: str,
    arguments: dict[str, object],
    source: str,
    method: str,
) -> None:
    result = await server.call_tool(name, arguments)

    assert result.is_error is False
    assert result.structured_content is not None
    assert result.structured_content["source_service"] == source
    assert result.structured_content["data"]["method"] == method


@pytest.mark.asyncio
async def test_module_detail_rejects_non_alma_urls(server: MCPServer) -> None:
    with pytest.raises(ToolError, match="public_search_modules"):
        await server.call_tool(
            "public_module_detail", {"detail_url": "http://127.0.0.1/admin"}
        )
