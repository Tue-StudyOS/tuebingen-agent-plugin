from __future__ import annotations

from typing import Any

import pytest
from mcp.server import MCPServer
from mcp.server.auth.provider import AccessToken

from tuebingen_plugin.alma_tools import register_alma_tools
from tuebingen_plugin.config import Settings
from tuebingen_plugin.connection_intents import ConnectionIntentRegistry
from tuebingen_plugin.sessions import AlmaSessionRegistry

_TIMETABLE_PAGE = """
<form id="plan">
  <select name="plan:scheduleConfiguration:anzeigeoptionen:changeTerm_input">
    <option value="236">Winter 2025/26</option>
    <option value="229" selected="selected">Sommer 2026</option>
  </select>
  <textarea name="plan:scheduleConfiguration:anzeigeoptionen:ical:cal_add">
    https://alma.example/export?hash=test&amp;termgroup=
  </textarea>
</form>
"""


class _TimetableClient:
    timetable_url = "https://alma.example/timetable"

    def __init__(self) -> None:
        self.requested_terms: list[str] = []

    def fetch_timetable_page(self) -> str:
        return _TIMETABLE_PAGE

    def fetch_timetable_for_term(self, term_label: str) -> dict[str, Any]:
        self.requested_terms.append(term_label)
        return {
            "term_label": term_label,
            "events": [],
            "occurrences": [],
            "available_terms": {"Sommer 2026": "229"},
        }


def _token() -> AccessToken:
    return AccessToken(
        token="test-bearer",  # noqa: S106 - synthetic token fixture
        client_id="agent",
        subject="student",
        scopes=["alma:read"],
    )


def _server(client: object) -> MCPServer[Any]:
    server: MCPServer[Any] = MCPServer("test")
    sessions = AlmaSessionRegistry(ttl_seconds=3600)
    sessions.put("student", client)
    register_alma_tools(
        server,
        settings=Settings(public_base_url="https://plugin.example"),
        sessions=sessions,
        intents=ConnectionIntentRegistry(ttl_seconds=600),
        token_provider=_token,
    )
    return server


@pytest.mark.asyncio
async def test_timetable_defaults_to_alma_selected_term() -> None:
    client = _TimetableClient()

    result = await _server(client).call_tool("alma_timetable", {})

    assert result.is_error is False
    assert result.structured_content is not None
    assert result.structured_content["data"]["term_label"] == "Sommer 2026"
    assert client.requested_terms == ["Sommer 2026"]


@pytest.mark.asyncio
async def test_timetable_accepts_full_semester_label_alias() -> None:
    client = _TimetableClient()

    result = await _server(client).call_tool(
        "alma_timetable", {"term_label": "Sommersemester 2026"}
    )

    assert result.is_error is False
    assert result.structured_content is not None
    assert result.structured_content["data"]["term_label"] == "Sommer 2026"
    assert client.requested_terms == ["Sommer 2026"]


@pytest.mark.asyncio
async def test_timetable_rejects_unknown_term_with_available_labels() -> None:
    client = _TimetableClient()

    result = await _server(client).call_tool(
        "alma_timetable", {"term_label": "Autumn 2099"}
    )

    assert result.is_error is True
    assert result.structured_content is not None
    assert result.structured_content["error"] == {
        "code": "invalid_request",
        "message": "The requested Alma timetable term is not available.",
        "available_terms": ["Winter 2025/26", "Sommer 2026"],
    }
    assert client.requested_terms == []
