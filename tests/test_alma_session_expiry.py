from __future__ import annotations

import pytest
from mcp.server import MCPServer
from mcp.server.auth.provider import AccessToken
from tue_api_wrapper.config import AlmaLoginError  # type: ignore[import-untyped]

from tuebingen_plugin.alma_tools import register_alma_tools
from tuebingen_plugin.config import Settings
from tuebingen_plugin.connection_intents import ConnectionIntentRegistry
from tuebingen_plugin.sessions import AlmaSessionRegistry


class _ExpiredClient:
    def fetch_account_profile(self) -> object:
        raise AlmaLoginError("redirected to login")


def _token() -> AccessToken:
    return AccessToken(
        token="test-bearer",  # noqa: S106 - synthetic token fixture
        client_id="agent",
        subject="auth0|student",
        scopes=["alma:read"],
    )


@pytest.mark.asyncio
async def test_expired_upstream_login_invalidates_linked_session() -> None:
    server = MCPServer("test")
    sessions = AlmaSessionRegistry(ttl_seconds=3600)
    sessions.put("auth0|student", _ExpiredClient())
    register_alma_tools(
        server,
        settings=Settings(public_base_url="https://plugin.example"),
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
