from __future__ import annotations

import pytest
from mcp.server import MCPServer
from mcp.server.auth.provider import AccessToken

from tuebingen_plugin.alma_tools import ALMA_TOOL_NAMES, register_alma_tools
from tuebingen_plugin.config import Settings
from tuebingen_plugin.connection_intents import ConnectionIntentRegistry
from tuebingen_plugin.sessions import AlmaSessionRegistry


class _Client:
    def fetch_course_catalog(self) -> list[dict[str, object]]:
        return [{"title": "Computer Science", "children": []}]

    def fetch_study_planner(self) -> dict[str, object]:
        return {
            "title": "Study planner",
            "modules": [{"title": "Robotics", "credits_earned": 6.0}],
        }


def _token() -> AccessToken:
    return AccessToken(
        token="test-bearer",  # noqa: S106 - synthetic test credential
        client_id="agent",
        subject="student",
        scopes=["alma:read"],
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("alma_course_catalog", "Computer Science"),
        ("alma_study_planner", "Study planner"),
    ],
)
async def test_extended_alma_reads(name: str, expected: str) -> None:
    server = MCPServer("extended-alma")
    sessions = AlmaSessionRegistry(3600)
    sessions.put("student", _Client())
    register_alma_tools(
        server,
        settings=Settings(public_base_url="https://plugin.example"),
        sessions=sessions,
        intents=ConnectionIntentRegistry(600),
        token_provider=_token,
    )

    result = await server.call_tool(name, {})

    assert name in ALMA_TOOL_NAMES
    assert result.is_error is False
    assert result.structured_content is not None
    assert expected in str(result.structured_content["data"])


@pytest.mark.asyncio
async def test_extended_alma_read_maps_unexpected_upstream_failure() -> None:
    class _BrokenClient(_Client):
        def fetch_study_planner(self) -> object:
            raise RuntimeError("synthetic upstream failure")

    server = MCPServer("extended-alma")
    sessions = AlmaSessionRegistry(3600)
    sessions.put("student", _BrokenClient())
    register_alma_tools(
        server,
        settings=Settings(public_base_url="https://plugin.example"),
        sessions=sessions,
        intents=ConnectionIntentRegistry(600),
        token_provider=_token,
    )

    result = await server.call_tool("alma_study_planner", {})

    assert result.is_error is True
    assert result.structured_content is not None
    assert result.structured_content["error"]["code"] == "upstream_unavailable"
