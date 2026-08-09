from __future__ import annotations

from typing import Any

from mcp.types import LATEST_PROTOCOL_VERSION
from starlette.testclient import TestClient

from tuebingen_plugin.config import Settings
from tuebingen_plugin.server import create_app


class _AlmaPublic:
    def search_modules(self, query: str, *, max_results: int) -> list[dict[str, Any]]:
        return [{"title": query, "limit": max_results}]

    def current_lectures(self, *, date: str | None, limit: int) -> list[dict[str, Any]]:
        return []


class _CampusPublic:
    def events(self, *, query: str, limit: int) -> list[dict[str, Any]]:
        return []

    def canteens(self, *, menu_date: str | None) -> list[dict[str, Any]]:
        return []

    def seat_availability(self) -> list[dict[str, Any]]:
        return []


class _TimmsPublic:
    def search(self, query: str, *, offset: int, limit: int) -> list[dict[str, Any]]:
        return []


class _PublicClient:
    alma = _AlmaPublic()
    campus = _CampusPublic()
    timms = _TimmsPublic()


def _settings() -> Settings:
    return Settings(
        public_base_url="https://plugin.example",
        auth0_issuer="https://auth.example/",
        auth0_audience="https://plugin.example/mcp",
        allowed_hosts="plugin.example,testserver",
        allowed_origins="https://plugin.example",
    )


def test_health_and_oauth_resource_metadata_are_public() -> None:
    app = create_app(_settings(), public_client_factory=_PublicClient)

    with TestClient(app, base_url="https://plugin.example") as client:
        health = client.get("/healthz")
        metadata = client.get("/.well-known/oauth-protected-resource/mcp")

    assert health.status_code == 200
    assert health.json() == {"status": "ok"}
    assert metadata.status_code == 200
    assert metadata.json()["resource"] == "https://plugin.example/mcp"
    assert metadata.json()["authorization_servers"] == ["https://auth.example/"]
    assert metadata.json()["scopes_supported"] == ["alma:read"]


def test_streamable_http_initializes_and_lists_public_and_alma_tools() -> None:
    app = create_app(_settings(), public_client_factory=_PublicClient)
    headers = {"Accept": "application/json, text/event-stream"}

    with TestClient(app, base_url="https://plugin.example") as client:
        initialized = client.post(
            "/mcp",
            headers=headers,
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": LATEST_PROTOCOL_VERSION,
                    "capabilities": {},
                    "clientInfo": {"name": "test", "version": "1"},
                },
            },
        )
        tools = client.post(
            "/mcp",
            headers=headers,
            json={"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
        )

    assert initialized.status_code == 200
    assert initialized.json()["result"]["serverInfo"]["name"] == "tuebingen-agent-plugin"
    assert tools.status_code == 200
    names = {tool["name"] for tool in tools.json()["result"]["tools"]}
    assert "public_search_modules" in names
    assert "alma_connection_status" in names


def test_public_tool_call_needs_no_bearer_token() -> None:
    app = create_app(_settings(), public_client_factory=_PublicClient)
    headers = {"Accept": "application/json, text/event-stream"}

    with TestClient(app, base_url="https://plugin.example") as client:
        response = client.post(
            "/mcp",
            headers=headers,
            json={
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {
                    "name": "public_search_modules",
                    "arguments": {"query": "AI", "max_results": 2},
                },
            },
        )

    assert response.status_code == 200
    result = response.json()["result"]
    assert result["isError"] is False
    assert result["structuredContent"]["data"] == [{"title": "AI", "limit": 2}]
