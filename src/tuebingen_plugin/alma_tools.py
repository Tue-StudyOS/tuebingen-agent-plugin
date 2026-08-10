from __future__ import annotations

import json
from base64 import b64encode
from collections.abc import Awaitable, Callable
from typing import Annotated, Any, Protocol, cast
from urllib.parse import quote

import anyio
from mcp.server import MCPServer
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.provider import AccessToken
from mcp.types import (
    BlobResourceContents,
    CallToolResult,
    EmbeddedResource,
    TextContent,
    ToolAnnotations,
)
from pydantic import Field
from tue_api_wrapper.config import AlmaLoginError  # type: ignore[import-untyped]

from tuebingen_plugin.alma_constants import ALMA_TOOL_NAMES as ALMA_TOOL_NAMES
from tuebingen_plugin.auth import require_identity
from tuebingen_plugin.config import Settings
from tuebingen_plugin.connection_intents import ConnectionIntentRegistry
from tuebingen_plugin.errors import PluginError
from tuebingen_plugin.oauth_challenge import build_oauth_challenge, oauth_error_meta
from tuebingen_plugin.progress import derive_academic_progress
from tuebingen_plugin.serialization import response_envelope, serialize
from tuebingen_plugin.sessions import AlmaSessionRegistry
from tuebingen_plugin.ui import WIDGET_URI, register_student_data_widget

_OAUTH = {
    "securitySchemes": [{"type": "oauth2", "scopes": ["alma:read"]}],
    "ui": {"resourceUri": WIDGET_URI},
    "openai/outputTemplate": WIDGET_URI,
}
_READ_ONLY = ToolAnnotations(
    read_only_hint=True,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=True,
)
TokenProvider = Callable[[], AccessToken | None]
Operation = Callable[[], Awaitable[object]]
DocumentId = Annotated[str, Field(min_length=1, max_length=512)]


class AlmaReadClient(Protocol):
    def fetch_account_profile(self) -> object: ...

    def fetch_timetable_for_term(self, term_label: str) -> object: ...

    def fetch_exam_overview(self) -> object: ...

    def fetch_enrollment_page(self, *, term: str | None = None) -> object: ...

    def list_studyservice_reports(self) -> object: ...

    def list_enrollment_reports(self) -> object: ...

    def download_document_by_id(self, doc_id: str) -> object: ...


def register_alma_tools(
    server: MCPServer[Any],
    *,
    settings: Settings,
    sessions: AlmaSessionRegistry,
    intents: ConnectionIntentRegistry,
    token_provider: TokenProvider = get_access_token,
) -> None:
    origin = str(settings.public_base_url).rstrip("/")
    oauth_challenge = build_oauth_challenge(settings.public_base_url, "alma:read")
    register_student_data_widget(server, settings)

    def resolve() -> tuple[str, AlmaReadClient]:
        identity = require_identity(token_provider(), "alma:read")
        return identity.subject, cast(AlmaReadClient, sessions.get(identity.subject))

    async def client_call(operation: Callable[[AlmaReadClient], object]) -> object:
        subject, client = resolve()
        try:
            result = await anyio.to_thread.run_sync(operation, client)
        except AlmaLoginError as error:
            sessions.disconnect(subject)
            raise PluginError(
                "session_expired", "The Alma session expired; link Alma again."
            ) from error
        sessions.refresh(subject)
        return result

    @server.tool(name="alma_connection_status", annotations=_READ_ONLY, meta=_OAUTH)
    async def connection_status() -> CallToolResult:
        """Check Alma linking and return a secure browser link when action is needed."""
        try:
            identity = require_identity(token_provider(), "alma:read")
            status = sessions.status(identity.subject)
            if status["connected"]:
                intent = intents.issue(identity.subject, purpose="disconnect")
                status["disconnect_url"] = _url(settings, "/disconnect/alma", intent.state)
            else:
                intent = intents.issue(identity.subject, purpose="connect")
                status["connection_url"] = _url(settings, "/connect/alma", intent.state)
            action = "/disconnect/alma" if status["connected"] else "/connect/alma"
            return _success(
                status,
                meta={
                    "tuebingen/connection": {
                        "action_url": f"{origin}{action}",
                        "state": intent.state,
                        "csrf_token": intent.csrf_token,
                        "channel": "widget",
                    }
                },
            )
        except PluginError as error:
            return _failure(error, oauth_challenge=oauth_challenge)

    @server.tool(name="alma_profile", annotations=_READ_ONLY, meta=_OAUTH)
    async def profile() -> CallToolResult:
        """Read the connected Alma account profile and raw role identifiers."""
        return await _data_result(
            lambda: client_call(lambda client: client.fetch_account_profile()),
            oauth_challenge=oauth_challenge,
        )

    @server.tool(name="alma_timetable", annotations=_READ_ONLY, meta=_OAUTH)
    async def timetable(term_label: str) -> CallToolResult:
        """Read the personal Alma timetable for an exact term label."""

        async def load() -> object:
            value = serialize(
                await client_call(
                    lambda client: client.fetch_timetable_for_term(term_label)
                )
            )
            if isinstance(value, dict):
                value.pop("export_url", None)
                value.pop("raw_ics", None)
            return value

        return await _data_result(load, oauth_challenge=oauth_challenge)

    @server.tool(name="alma_academic_progress", annotations=_READ_ONLY, meta=_OAUTH)
    async def academic_progress() -> CallToolResult:
        """Calculate credits backed only by explicit passed Alma exam records."""

        async def load() -> object:
            records = await client_call(lambda client: client.fetch_exam_overview())
            if not isinstance(records, (list, tuple)):
                raise PluginError(
                    "upstream_unavailable", "Alma returned an unexpected result."
                )
            return derive_academic_progress(records)

        return await _data_result(load, oauth_challenge=oauth_challenge)

    @server.tool(name="alma_exams", annotations=_READ_ONLY, meta=_OAUTH)
    async def exams() -> CallToolResult:
        """Read Alma exam rows, including published grade, credits, and status."""
        return await _data_result(
            lambda: client_call(lambda client: client.fetch_exam_overview()),
            oauth_challenge=oauth_challenge,
        )

    @server.tool(name="alma_enrolments", annotations=_READ_ONLY, meta=_OAUTH)
    async def enrolments(term: str | None = None) -> CallToolResult:
        """Read personal Alma course and exam enrolments, optionally for one term."""
        return await _data_result(
            lambda: client_call(lambda client: client.fetch_enrollment_page(term=term)),
            oauth_challenge=oauth_challenge,
        )

    @server.tool(name="alma_list_documents", annotations=_READ_ONLY, meta=_OAUTH)
    async def list_documents() -> CallToolResult:
        """List official Alma reports before the user selects one to fetch."""

        async def load() -> object:
            def collect(client: AlmaReadClient) -> list[dict[str, object]]:
                return _document_list(client)

            return await client_call(collect)

        return await _data_result(load, oauth_challenge=oauth_challenge)

    @server.tool(name="alma_get_document", annotations=_READ_ONLY, meta=_OAUTH)
    async def get_document(document_id: DocumentId) -> CallToolResult:
        """Fetch one explicitly selected Alma report as a PDF resource."""
        try:
            downloaded = await client_call(
                lambda client: client.download_document_by_id(document_id)
            )
            data = _field(downloaded, "data")
            if not isinstance(data, bytes):
                raise PluginError(
                    "document_not_found", "Alma did not return the selected document."
                )
            filename = str(_field(downloaded, "filename") or "alma-document.pdf")
            content_type = str(_field(downloaded, "content_type") or "application/pdf")
            metadata = {
                "source_service": "alma",
                "filename": filename,
                "content_type": content_type,
                "size_bytes": len(data),
            }
            resource = EmbeddedResource(
                resource=BlobResourceContents(
                    uri=f"alma-document:///{quote(filename)}",
                    mime_type=content_type,
                    blob=b64encode(data).decode("ascii"),
                )
            )
            return CallToolResult(
                content=[TextContent(type="text", text=f"Fetched {filename}."), resource],
                structured_content=metadata,
            )
        except PluginError as error:
            return _failure(error, oauth_challenge=oauth_challenge)
        except Exception:
            return _failure(
                PluginError(
                    "upstream_unavailable", "The Alma document could not be fetched."
                ),
                oauth_challenge=oauth_challenge,
            )


async def _data_result(operation: Operation, *, oauth_challenge: str) -> CallToolResult:
    try:
        payload = response_envelope("alma", await operation())
        return _success(payload)
    except PluginError as error:
        return _failure(error, oauth_challenge=oauth_challenge)
    except Exception:
        return _failure(
            PluginError("upstream_unavailable", "Alma is temporarily unavailable."),
            oauth_challenge=oauth_challenge,
        )


def _success(
    payload: dict[str, Any], *, meta: dict[str, Any] | None = None
) -> CallToolResult:
    return CallToolResult(
        content=[TextContent(type="text", text=json.dumps(payload, ensure_ascii=False))],
        structured_content=payload,
        _meta=meta,
    )


def _failure(error: PluginError, *, oauth_challenge: str) -> CallToolResult:
    payload = error.as_dict()
    return CallToolResult(
        content=[TextContent(type="text", text=json.dumps(payload))],
        structured_content=payload,
        is_error=True,
        _meta=oauth_error_meta(error, oauth_challenge=oauth_challenge),
    )


def _document_list(client: AlmaReadClient) -> list[dict[str, object]]:
    documents: list[dict[str, object]] = []
    seen: set[str] = set()
    for kind, records in (
        ("studyservice", client.list_studyservice_reports()),
        ("enrolment", client.list_enrollment_reports()),
    ):
        serialized = serialize(records)
        if not isinstance(serialized, list):
            continue
        for record in serialized:
            if not isinstance(record, dict):
                continue
            document_id = record.get("trigger_name")
            if not isinstance(document_id, str) or document_id in seen:
                continue
            seen.add(document_id)
            documents.append(
                {"document_id": document_id, "kind": kind, "label": record.get("label")}
            )
    return documents


def _url(settings: Settings, path: str, state: str) -> str:
    return f"{str(settings.public_base_url).rstrip('/')}{path}?state={quote(state)}"


def _field(value: object, name: str) -> object:
    if isinstance(value, dict):
        return value.get(name)
    return getattr(value, name, None)
