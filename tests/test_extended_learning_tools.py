from __future__ import annotations

from typing import Any

import pytest
from mcp.server import MCPServer
from mcp.server.auth.provider import AccessToken

from tuebingen_plugin.ilias_tools import register_ilias_tools
from tuebingen_plugin.moodle_tools import register_moodle_tools
from tuebingen_plugin.sessions import AlmaSessionRegistry


class _Ilias:
    def fetch_root_page(self) -> dict[str, object]:
        return {"title": "ILIAS dashboard"}

    def fetch_forum_topics(self, target: str) -> list[dict[str, object]]:
        return [{"target": target, "title": "Discussion"}]

    def fetch_exercise_assignments(self, target: str) -> list[dict[str, object]]:
        return [
            {
                "target": target,
                "title": "Exercise 1",
                "team_action_url": "https://ilias.example/join-team?sesskey=secret",
            }
        ]

    def fetch_course_assignments(self, target: str) -> dict[str, object]:
        return {"target": target, "title": "Course assignments"}


class _Moodle:
    def fetch_category_page(self, category_id: int | None) -> dict[str, object]:
        return {"category_id": category_id, "title": "Computer Science"}

    def fetch_messages(self) -> dict[str, object]:
        return {"items": [{"subject": "Project group"}]}


def _token() -> AccessToken:
    return AccessToken(
        token="test-bearer",  # noqa: S106 - synthetic test credential
        client_id="agent",
        subject="student",
        scopes=["ilias:read", "moodle:read"],
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("name", "arguments", "expected"),
    [
        ("ilias_root", {}, "ILIAS dashboard"),
        ("ilias_forum_topics", {"target": "goto.php/crs/42"}, "Discussion"),
        (
            "ilias_exercise_assignments",
            {"target": "goto.php/crs/42"},
            "Exercise 1",
        ),
        (
            "ilias_course_assignments",
            {"target": "goto.php/crs/42"},
            "Course assignments",
        ),
        ("moodle_categories", {"category_id": 7}, "Computer Science"),
        ("moodle_messages", {}, "Project group"),
    ],
)
async def test_extended_learning_reads(
    name: str, arguments: dict[str, Any], expected: str
) -> None:
    server = MCPServer("extended-learning")
    ilias = AlmaSessionRegistry(3600)
    moodle = AlmaSessionRegistry(3600)
    ilias.put("student", _Ilias())
    moodle.put("student", _Moodle())
    register_ilias_tools(server, sessions=ilias, token_provider=_token)
    register_moodle_tools(server, sessions=moodle, token_provider=_token)

    result = await server.call_tool(name, arguments)

    assert result.is_error is False
    assert result.structured_content is not None
    assert expected in str(result.structured_content["data"])
    assert "action_url" not in str(result.structured_content["data"])
