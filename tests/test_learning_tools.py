from __future__ import annotations

from typing import Any

import pytest
from mcp.server import MCPServer
from mcp.server.auth.provider import AccessToken

from tuebingen_plugin.ilias_tools import ILIAS_TOOL_NAMES, register_ilias_tools
from tuebingen_plugin.moodle_tools import MOODLE_TOOL_NAMES, register_moodle_tools
from tuebingen_plugin.sessions import AlmaSessionRegistry


class _Ilias:
    def fetch_membership_overview(self) -> list[dict[str, object]]:
        return [{"title": "AI Lab", "url": "https://ilias.example/course"}]

    def fetch_task_overview(self) -> list[dict[str, object]]:
        return [{"title": "Submit report", "status": "open"}]

    def fetch_assignment_deadlines(
        self, *, course_limit: int, assignment_limit: int
    ) -> list[dict[str, object]]:
        return [{"course_limit": course_limit, "assignment_limit": assignment_limit}]

    def fetch_content_page(self, target: str) -> dict[str, object]:
        return {"target": target, "items": [{"title": "Lecture 1"}]}


class _Moodle:
    def fetch_dashboard(
        self, *, event_limit: int, course_limit: int, recent_limit: int
    ) -> dict[str, object]:
        return {
            "event_limit": event_limit,
            "course_limit": course_limit,
            "recent_limit": recent_limit,
        }

    def fetch_calendar(self, *, days: int, limit: int) -> dict[str, object]:
        return {"days": days, "limit": limit}

    def fetch_enrolled_courses(
        self, *, classification: str, limit: int, offset: int
    ) -> dict[str, object]:
        return {"classification": classification, "limit": limit, "offset": offset}

    def fetch_course_detail(self, course_id: int) -> dict[str, object]:
        return {"course_id": course_id, "title": "Scientific Discovery"}

    def fetch_grades(self) -> dict[str, object]:
        return {"items": [{"course": "Scientific Discovery", "grade": None}]}

    def fetch_notifications(self) -> dict[str, object]:
        return {"items": [{"title": "New material"}]}


def _token() -> AccessToken:
    return AccessToken(
        token="test-bearer",  # noqa: S106 - synthetic test credential
        client_id="agent",
        subject="student",
        scopes=["ilias:read", "moodle:read"],
    )


@pytest.fixture
def components() -> tuple[MCPServer, AlmaSessionRegistry, AlmaSessionRegistry]:
    server = MCPServer("test")
    ilias = AlmaSessionRegistry(3600)
    moodle = AlmaSessionRegistry(3600)
    ilias.put("student", _Ilias())
    moodle.put("student", _Moodle())
    register_ilias_tools(server, sessions=ilias, token_provider=_token)
    register_moodle_tools(server, sessions=moodle, token_provider=_token)
    return server, ilias, moodle


@pytest.mark.asyncio
async def test_learning_tools_are_read_only_and_independently_scoped(
    components: tuple[MCPServer, AlmaSessionRegistry, AlmaSessionRegistry],
) -> None:
    tools = {tool.name: tool for tool in await components[0].list_tools()}

    assert set(tools) == {*ILIAS_TOOL_NAMES, *MOODLE_TOOL_NAMES}
    for name in ILIAS_TOOL_NAMES:
        assert tools[name].meta["securitySchemes"] == [
            {"type": "oauth2", "scopes": ["ilias:read"]}
        ]
    for name in MOODLE_TOOL_NAMES:
        assert tools[name].meta["securitySchemes"] == [
            {"type": "oauth2", "scopes": ["moodle:read"]}
        ]
    for tool in tools.values():
        assert tool.annotations is not None
        assert tool.annotations.read_only_hint is True
        assert tool.annotations.destructive_hint is False


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("name", "arguments", "source", "expected"),
    [
        ("ilias_memberships", {}, "ilias", {"title": "AI Lab"}),
        ("ilias_tasks", {}, "ilias", {"title": "Submit report"}),
        (
            "ilias_assignment_deadlines",
            {"course_limit": 3, "assignment_limit": 5},
            "ilias",
            {"course_limit": 3, "assignment_limit": 5},
        ),
        (
            "ilias_content",
            {"target": "goto.php/crs/42"},
            "ilias",
            {"target": "goto.php/crs/42"},
        ),
        (
            "moodle_dashboard",
            {"event_limit": 2, "course_limit": 3, "recent_limit": 4},
            "moodle",
            {"event_limit": 2, "course_limit": 3, "recent_limit": 4},
        ),
        (
            "moodle_calendar",
            {"days": 14, "limit": 8},
            "moodle",
            {"days": 14, "limit": 8},
        ),
        (
            "moodle_courses",
            {"classification": "all", "limit": 6, "offset": 2},
            "moodle",
            {"classification": "all", "limit": 6, "offset": 2},
        ),
        (
            "moodle_course",
            {"course_id": 17},
            "moodle",
            {"course_id": 17, "title": "Scientific Discovery"},
        ),
        (
            "moodle_grades",
            {},
            "moodle",
            {"course": "Scientific Discovery", "grade": None},
        ),
        (
            "moodle_notifications",
            {},
            "moodle",
            {"title": "New material"},
        ),
    ],
)
async def test_learning_tool_contracts(
    components: tuple[MCPServer, AlmaSessionRegistry, AlmaSessionRegistry],
    name: str,
    arguments: dict[str, Any],
    source: str,
    expected: dict[str, Any],
) -> None:
    result = await components[0].call_tool(name, arguments)

    assert result.is_error is False
    assert result.structured_content is not None
    assert result.structured_content["source_service"] == source
    data = result.structured_content["data"]
    if name in {"ilias_memberships", "ilias_tasks", "ilias_assignment_deadlines"}:
        data = data[0]
    elif name in {"moodle_grades", "moodle_notifications"}:
        data = data["items"][0]
    for key, value in expected.items():
        assert data[key] == value
