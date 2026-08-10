from __future__ import annotations

import json
from base64 import b64encode
from pathlib import PurePath
from typing import Annotated, Any, Protocol, cast
from urllib.parse import quote

from mcp.server import MCPServer
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.types import (
    BlobResourceContents,
    CallToolResult,
    EmbeddedResource,
    TextContent,
)
from pydantic import AnyHttpUrl, Field
from tue_api_wrapper.ppi_client import (  # type: ignore[import-untyped]
    PpiAccessError,
    PpiAuthenticationError,
)

from tuebingen_plugin.errors import PluginError
from tuebingen_plugin.ppi_projection import safe_ppi_borrowed, safe_ppi_catalog
from tuebingen_plugin.read_service import (
    READ_ONLY,
    ConnectedReadService,
    TokenProvider,
    tool_meta,
)
from tuebingen_plugin.sessions import AlmaSessionRegistry

PPI_TOOL_NAMES = (
    "ppi_lecture_catalog",
    "ppi_borrowed_lectures",
    "ppi_download_lecture",
)
_SCOPE = "ppi:read"
_MAX_DOWNLOAD_BYTES = 20 * 1024 * 1024
_DEFAULT_BASE_URL = AnyHttpUrl("https://plugin.example")
LectureId = Annotated[int, Field(ge=1)]


class PpiReadClient(Protocol):
    def fetch_lecture_catalog(self) -> object: ...

    def fetch_borrowed_lectures(self) -> object: ...

    def download_lecture(self, lecture_id: int) -> object: ...


def register_ppi_tools(
    server: MCPServer[Any],
    *,
    sessions: AlmaSessionRegistry,
    public_base_url: AnyHttpUrl = _DEFAULT_BASE_URL,
    token_provider: TokenProvider = get_access_token,
) -> None:
    service = ConnectedReadService(
        name="ppi",
        scope=_SCOPE,
        sessions=sessions,
        token_provider=token_provider,
        public_base_url=public_base_url,
        session_error_types=(PpiAuthenticationError,),
    )

    @server.tool(name="ppi_lecture_catalog", annotations=READ_ONLY, meta=tool_meta(_SCOPE))
    async def lecture_catalog() -> CallToolResult:
        """Read the PPI lecture catalogue and current informational token count."""
        return await service.call(
            lambda value: safe_ppi_catalog(
                cast(PpiReadClient, value).fetch_lecture_catalog()
            )
        )

    @server.tool(
        name="ppi_borrowed_lectures", annotations=READ_ONLY, meta=tool_meta(_SCOPE)
    )
    async def borrowed_lectures() -> CallToolResult:
        """List PPI protocols already borrowed by the connected account."""
        return await service.call(
            lambda value: safe_ppi_borrowed(
                cast(PpiReadClient, value).fetch_borrowed_lectures()
            )
        )

    @server.tool(name="ppi_download_lecture", annotations=READ_ONLY, meta=tool_meta(_SCOPE))
    async def download_lecture(lecture_id: LectureId) -> CallToolResult:
        """Download one explicitly selected, already-entitled PPI protocol archive."""
        try:
            downloaded = await service.run(
                lambda value: _download(cast(PpiReadClient, value), lecture_id)
            )
            return _download_result(downloaded, lecture_id)
        except PluginError as error:
            return service.failure(error)


def _download(client: PpiReadClient, lecture_id: int) -> object:
    try:
        return client.download_lecture(lecture_id)
    except PpiAccessError as error:
        raise PluginError(
            "not_entitled", "The selected PPI protocol is not available for download."
        ) from error


def _download_result(value: object, lecture_id: int) -> CallToolResult:
    data = _field(value, "data")
    content_type = _field(value, "content_type")
    if (
        not isinstance(data, bytes)
        or not data
        or len(data) > _MAX_DOWNLOAD_BYTES
        or content_type != "application/zip"
    ):
        raise PluginError(
            "invalid_download", "PPI returned an invalid or oversized protocol archive."
        )
    filename_value = _field(value, "filename")
    filename = PurePath(filename_value).name if isinstance(filename_value, str) else ""
    if not filename or not filename.lower().endswith(".zip"):
        raise PluginError("invalid_download", "PPI returned an invalid archive name.")
    metadata = {
        "source_service": "ppi",
        "lecture_id": lecture_id,
        "filename": filename,
        "content_type": content_type,
        "size_bytes": len(data),
    }
    resource = EmbeddedResource(
        resource=BlobResourceContents(
            uri=f"ppi-protocol:///{quote(filename)}",
            mime_type=content_type,
            blob=b64encode(data).decode("ascii"),
        )
    )
    return CallToolResult(
        content=[
            TextContent(type="text", text=json.dumps(metadata, ensure_ascii=False)),
            resource,
        ],
        structured_content=metadata,
    )


def _field(value: object, key: str) -> object:
    if isinstance(value, dict):
        return value.get(key)
    return getattr(value, key, None)
