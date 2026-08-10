from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest
from mcp.server import MCPServer
from mcp.server.auth.provider import AccessToken

from tuebingen_plugin.ppi_tools import PPI_TOOL_NAMES, register_ppi_tools
from tuebingen_plugin.sessions import AlmaSessionRegistry


class _PpiClient:
    download_data = b"PK\x03\x04protocol"
    download_type = "application/zip"

    def fetch_lecture_catalog(self) -> object:
        return SimpleNamespace(
            tokens=3,
            source_url="https://ppi.example/lectures.php?token=secret",
            lectures=[
                SimpleNamespace(
                    id=17,
                    title="Natural Language Processing",
                    protocol_count=4,
                    borrowed=True,
                    can_borrow=True,
                    borrow_url="https://ppi.example/borrow?csrf=secret",
                )
            ],
        )

    def fetch_borrowed_lectures(self) -> object:
        return SimpleNamespace(
            tokens=3,
            source_url="https://ppi.example/download.php",
            lectures=[
                SimpleNamespace(
                    id=17,
                    title="Natural Language Processing",
                    borrowed_until="2026-08-17",
                    download_available=True,
                    source_url="https://ppi.example/download.php?lecture=17",
                )
            ],
        )

    def download_lecture(self, lecture_id: int) -> object:
        return SimpleNamespace(
            lecture_id=lecture_id,
            filename="Natural_Language_Processing.zip",
            content_type=self.download_type,
            data=self.download_data,
            source_url="https://ppi.example/download.php?token=secret",
        )


def _token() -> AccessToken:
    return AccessToken(
        token="synthetic-token",  # noqa: S106
        client_id="agent",
        subject="student",
        scopes=["ppi:read"],
    )


@pytest.fixture
def components() -> tuple[MCPServer[Any], _PpiClient]:
    server = MCPServer("ppi")
    sessions = AlmaSessionRegistry(300, service_name="PPI")
    client = _PpiClient()
    sessions.put("student", client)
    register_ppi_tools(server, sessions=sessions, token_provider=_token)
    return server, client


@pytest.mark.asyncio
async def test_ppi_tools_are_read_only_and_separately_scoped(
    components: tuple[MCPServer[Any], _PpiClient],
) -> None:
    tools = {item.name: item for item in await components[0].list_tools()}

    assert set(tools) == set(PPI_TOOL_NAMES)
    for tool in tools.values():
        assert tool.meta["securitySchemes"] == [{"type": "oauth2", "scopes": ["ppi:read"]}]
        assert tool.annotations.read_only_hint is True
        assert tool.annotations.destructive_hint is False
    assert "ppi_borrow_lecture" not in tools
    assert "ppi_request_tokens" not in tools


@pytest.mark.asyncio
async def test_ppi_catalogues_omit_sources_and_mutation_affordances(
    components: tuple[MCPServer[Any], _PpiClient],
) -> None:
    catalog = await components[0].call_tool("ppi_lecture_catalog", {})
    borrowed = await components[0].call_tool("ppi_borrowed_lectures", {})

    assert catalog.structured_content["data"] == {
        "tokens": 3,
        "lectures": [
            {
                "id": 17,
                "title": "Natural Language Processing",
                "protocol_count": 4,
                "borrowed": True,
            }
        ],
    }
    assert borrowed.structured_content["data"] == {
        "tokens": 3,
        "lectures": [
            {
                "id": 17,
                "title": "Natural Language Processing",
                "borrowed_until": "2026-08-17",
                "download_available": True,
            }
        ],
    }
    rendered = f"{catalog.structured_content}{borrowed.structured_content}"
    assert "source_url" not in rendered
    assert "borrow_url" not in rendered
    assert "csrf" not in rendered
    assert "can_borrow" not in rendered


@pytest.mark.asyncio
async def test_selected_ppi_download_is_a_bounded_zip_resource(
    components: tuple[MCPServer[Any], _PpiClient],
) -> None:
    result = await components[0].call_tool("ppi_download_lecture", {"lecture_id": 17})

    assert result.is_error is False
    assert result.structured_content == {
        "source_service": "ppi",
        "lecture_id": 17,
        "filename": "Natural_Language_Processing.zip",
        "content_type": "application/zip",
        "size_bytes": len(_PpiClient.download_data),
    }
    resource = result.content[-1]
    assert resource.type == "resource"
    assert resource.resource.mime_type == "application/zip"
    assert "source_url" not in str(result.structured_content)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("content_type", "data"),
    [
        ("text/html", b"<form>login</form>"),
        ("application/zip", b"x" * (20 * 1024 * 1024 + 1)),
    ],
)
async def test_ppi_download_rejects_wrong_type_and_oversize(
    components: tuple[MCPServer[Any], _PpiClient],
    content_type: str,
    data: bytes,
) -> None:
    components[1].download_type = content_type
    components[1].download_data = data

    result = await components[0].call_tool("ppi_download_lecture", {"lecture_id": 17})

    assert result.is_error is True
    assert result.structured_content["error"]["code"] == "invalid_download"
