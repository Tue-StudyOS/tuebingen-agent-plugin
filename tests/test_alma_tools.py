from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pytest
from mcp.server import MCPServer
from mcp.server.auth.provider import AccessToken
from tue_api_wrapper.config import AlmaLoginError  # type: ignore[import-untyped]

from tuebingen_plugin.alma_tools import ALMA_TOOL_NAMES, register_alma_tools
from tuebingen_plugin.config import Settings
from tuebingen_plugin.connection_intents import ConnectionIntentRegistry
from tuebingen_plugin.sessions import AlmaSessionRegistry


@dataclass(frozen=True)
class _Exam:
    title: str
    status: str
    cp: str
    grade: str


@dataclass(frozen=True)
class _Downloaded:
    source_url: str
    final_url: str
    filename: str
    content_type: str
    data: bytes


class _Client:
    timetable_url = "https://alma.example/timetable"

    def fetch_account_profile(self) -> dict[str, Any]:
        return {"current_role": "student", "available_roles": ("student",)}

    def fetch_timetable_page(self) -> str:
        return """
        <form id="plan">
          <select name="plan:scheduleConfiguration:anzeigeoptionen:changeTerm_input">
            <option value="20262" selected="selected">Summer 2026</option>
          </select>
        </form>
        """

    def fetch_timetable_for_term(self, term_label: str) -> dict[str, Any]:
        return {
            "term_label": term_label,
            "term_id": "20262",
            "export_url": "https://signed.example/calendar",
            "raw_ics": "PRIVATE ICS",
            "events": [{"summary": "Robotics"}],
            "occurrences": [],
            "available_terms": {term_label: "20262"},
        }

    def fetch_exam_overview(self) -> tuple[_Exam, ...]:
        return (_Exam("Robotics", "BE", "6", "1,7"),)

    def fetch_enrollment_page(self, *, term: str | None = None) -> dict[str, Any]:
        return {"selected_term": term, "entries": [{"title": "Robotics"}]}


class _Documents:
    def list_documents(self, client: object) -> list[dict[str, object]]:
        return [
            {
                "document_id": "exam:exam-tor",
                "kind": "exam",
                "label": "Transcript of records",
            },
            {
                "document_id": "studyservice:study-cert",
                "kind": "studyservice",
                "label": "Enrollment certificate",
            },
            {
                "document_id": "enrolment:enrol-list",
                "kind": "enrolment",
                "label": "Enrolments",
            },
        ]

    def download(self, client: object, document_id: str) -> _Downloaded:
        return _Downloaded(
            source_url="https://signed.example/source",
            final_url="https://signed.example/final",
            filename=f"{document_id}.pdf",
            content_type="application/pdf",
            data=b"%PDF-test",
        )


def _settings() -> Settings:
    return Settings(public_base_url="https://plugin.example")


def _token(scopes: list[str] | None = None) -> AccessToken:
    return AccessToken(
        token="test-bearer",  # noqa: S106 - synthetic token fixture
        client_id="agent",
        subject="auth0|student",
        scopes=scopes or ["alma:read"],
    )


@pytest.fixture
def components() -> tuple[MCPServer, AlmaSessionRegistry, ConnectionIntentRegistry]:
    server = MCPServer("test")
    sessions = AlmaSessionRegistry(ttl_seconds=3600)
    intents = ConnectionIntentRegistry(ttl_seconds=600)
    register_alma_tools(
        server,
        settings=_settings(),
        sessions=sessions,
        intents=intents,
        documents=_Documents(),
        token_provider=_token,
    )
    return server, sessions, intents


@pytest.mark.asyncio
async def test_alma_tools_advertise_oauth_and_read_only(
    components: tuple[Any, ...],
) -> None:
    server = components[0]
    tools = {tool.name: tool for tool in await server.list_tools()}

    assert set(tools) == set(ALMA_TOOL_NAMES)
    for tool in tools.values():
        assert tool.description
        assert tool.meta["securitySchemes"] == [{"type": "oauth2", "scopes": ["alma:read"]}]
        assert tool.annotations is not None
        assert tool.annotations.read_only_hint is True
        assert tool.annotations.destructive_hint is False

    ui_tools = {
        "alma_connection_status",
        "alma_profile",
        "alma_timetable",
        "alma_academic_progress",
        "alma_exams",
        "alma_enrolments",
        "alma_list_documents",
        "alma_get_document",
    }
    for name in ui_tools:
        assert tools[name].meta["ui"] == {
            "resourceUri": "ui://tuebingen/student-data-v1.html"
        }
        assert (
            tools[name].meta["openai/outputTemplate"]
            == "ui://tuebingen/student-data-v1.html"
        )


@pytest.mark.asyncio
async def test_connection_status_prompts_for_browser_link(
    components: tuple[Any, ...],
) -> None:
    server = components[0]

    result = await server.call_tool("alma_connection_status", {})

    assert result.is_error is False
    assert result.structured_content is not None
    assert result.structured_content["connected"] is False
    assert result.structured_content["connection_url"].startswith(
        "https://plugin.example/connect/alma?state="
    )
    assert result.meta is not None
    handoff = result.meta["tuebingen/connection"]
    assert handoff["action_url"] == "https://plugin.example/connect/alma"
    assert handoff["state"]
    assert handoff["csrf_token"]
    assert handoff["state"] in result.structured_content["connection_url"]
    assert handoff["csrf_token"] not in str(result.structured_content)
    assert handoff["csrf_token"] not in str(result.content)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("name", "arguments", "assertion"),
    [
        ("alma_profile", {}, lambda data: data["current_role"] == "student"),
        (
            "alma_timetable",
            {"term_label": "Summer 2026"},
            lambda data: "raw_ics" not in data,
        ),
        ("alma_exams", {}, lambda data: data[0]["grade"] == "1,7"),
        (
            "alma_enrolments",
            {"term": "Summer 2026"},
            lambda data: data["selected_term"] == "Summer 2026",
        ),
        (
            "alma_list_documents",
            {},
            lambda data: (
                [item["kind"] for item in data] == ["exam", "studyservice", "enrolment"]
            ),
        ),
        ("alma_academic_progress", {}, lambda data: data["earned_credits"] == 6),
    ],
)
async def test_connected_alma_read_tools(
    components: tuple[Any, ...],
    name: str,
    arguments: dict[str, Any],
    assertion: Any,
) -> None:
    server, sessions, _ = components
    sessions.put("auth0|student", _Client())

    result = await server.call_tool(name, arguments)

    assert result.is_error is False
    assert result.structured_content is not None
    assert result.structured_content["source_service"] == "alma"
    assert assertion(result.structured_content["data"])


@pytest.mark.asyncio
async def test_document_fetch_returns_blob_without_signed_urls(
    components: tuple[Any, ...],
) -> None:
    server, sessions, _ = components
    sessions.put("auth0|student", _Client())

    listed = await server.call_tool("alma_list_documents", {})
    assert listed.structured_content is not None
    transcript = listed.structured_content["data"][0]

    result = await server.call_tool(
        "alma_get_document", {"document_id": transcript["document_id"]}
    )

    assert result.is_error is False
    assert result.structured_content is not None
    assert result.structured_content["filename"].endswith(".pdf")
    assert transcript["label"] == "Transcript of records"
    assert transcript["kind"] == "exam"
    assert "source_url" not in result.structured_content
    assert "final_url" not in result.structured_content
    resource = result.content[-1]
    assert resource.type == "resource"
    assert resource.resource.mime_type == "application/pdf"


@pytest.mark.asyncio
async def test_private_tool_returns_typed_connection_error(
    components: tuple[Any, ...],
) -> None:
    server = components[0]

    result = await server.call_tool("alma_profile", {})

    assert result.is_error is True
    assert result.structured_content is not None
    assert result.structured_content["error"]["code"] == "connection_required"
    assert result.meta is not None and "mcp/www_authenticate" in result.meta


@pytest.mark.asyncio
async def test_private_tool_rejects_missing_scope() -> None:
    server = MCPServer("test")
    register_alma_tools(
        server,
        settings=_settings(),
        sessions=AlmaSessionRegistry(ttl_seconds=3600),
        intents=ConnectionIntentRegistry(ttl_seconds=600),
        token_provider=lambda: _token(["openid"]),
    )

    result = await server.call_tool("alma_profile", {})

    assert result.is_error is True
    assert result.structured_content is not None
    assert result.structured_content["error"]["code"] == "not_authorized"


@pytest.mark.asyncio
async def test_expired_upstream_login_invalidates_linked_session() -> None:
    class _ExpiredClient(_Client):
        def fetch_account_profile(self) -> object:
            raise AlmaLoginError("redirected to login")

    server = MCPServer("test")
    sessions = AlmaSessionRegistry(ttl_seconds=3600)
    sessions.put("auth0|student", _ExpiredClient())
    register_alma_tools(
        server,
        settings=_settings(),
        sessions=sessions,
        intents=ConnectionIntentRegistry(ttl_seconds=600),
        token_provider=_token,
    )

    result = await server.call_tool("alma_profile", {})

    assert result.is_error is True
    assert result.structured_content is not None
    assert result.structured_content["error"]["code"] == "session_expired"
    assert result.meta is not None and "mcp/www_authenticate" in result.meta
    assert sessions.status("auth0|student") == {"connected": False}
