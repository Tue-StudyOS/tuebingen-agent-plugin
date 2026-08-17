from __future__ import annotations

from typing import Any

import pytest
from mcp.server.auth.provider import AccessToken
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
    assert metadata.json()["authorization_servers"] == ["https://plugin.example/"]
    assert metadata.json()["scopes_supported"] == [
        "alma:read",
        "ilias:read",
        "moodle:read",
        "mail:read",
        "ppi:read",
    ]


def test_all_routes_reject_untrusted_host_header() -> None:
    app = create_app(_settings(), public_client_factory=_PublicClient)

    with TestClient(app, base_url="https://attacker.example") as client:
        response = client.get("/healthz")

    assert response.status_code == 400


def test_oauth_endpoints_reject_oversized_request_body() -> None:
    app = create_app(_settings(), public_client_factory=_PublicClient)

    with TestClient(app, base_url="https://plugin.example") as client:
        response = client.post(
            "/register",
            content=b"x" * (64 * 1024 + 1),
            headers={"Content-Type": "application/json"},
        )

    assert response.status_code == 413
    assert response.json() == {"error": "request_too_large"}


def test_mcp_rejects_oversized_request_body_before_protocol_parsing() -> None:
    app = create_app(_settings(), public_client_factory=_PublicClient)

    with TestClient(app, base_url="https://plugin.example") as client:
        response = client.post(
            "/mcp",
            content=b"x" * (64 * 1024 + 1),
            headers={
                "Accept": "application/json, text/event-stream",
                "Content-Type": "application/json",
            },
        )

    assert response.status_code == 413
    assert response.json() == {"error": "request_too_large"}


def test_mcp_rejects_chunked_oversized_request_body() -> None:
    app = create_app(_settings(), public_client_factory=_PublicClient)

    def chunks() -> Any:
        yield b"x" * (32 * 1024)
        yield b"y" * (32 * 1024 + 1)

    with TestClient(app, base_url="https://plugin.example") as client:
        response = client.post(
            "/mcp",
            content=chunks(),
            headers={
                "Accept": "application/json, text/event-stream",
                "Content-Type": "application/json",
            },
        )

    assert response.status_code == 413
    assert response.json() == {"error": "request_too_large"}


def test_stateless_mcp_rejects_long_lived_get_transport() -> None:
    app = create_app(_settings(), public_client_factory=_PublicClient)

    with TestClient(app, base_url="https://plugin.example") as client:
        response = client.get("/mcp", headers={"Accept": "application/json"})

    assert response.status_code == 405
    assert response.headers["allow"] == "POST"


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


class _TokenVerifier:
    async def verify_token(self, token: str) -> AccessToken | None:
        if token == "valid":  # noqa: S105 - synthetic token fixture
            return AccessToken(
                token=token,
                client_id="agent",
                subject="auth0|student",
                scopes=["alma:read"],
            )
        if token == "missing-scope":  # noqa: S105 - synthetic token fixture
            return AccessToken(
                token=token,
                client_id="agent",
                subject="auth0|student",
                scopes=["openid"],
            )
        return None


@pytest.mark.parametrize(
    ("authorization", "expected_status", "expected_error"),
    [
        (None, 401, "invalid_token"),
        ("Bearer invalid", 401, "invalid_token"),
        ("Bearer missing-scope", 401, "invalid_token"),
    ],
)
def test_private_tool_emits_transport_level_oauth_challenge(
    authorization: str | None,
    expected_status: int,
    expected_error: str,
) -> None:
    app = create_app(
        _settings(),
        public_client_factory=_PublicClient,
        token_verifier=_TokenVerifier(),
    )
    headers = {"Accept": "application/json, text/event-stream"}
    if authorization is not None:
        headers["Authorization"] = authorization

    with TestClient(app, base_url="https://plugin.example") as client:
        response = client.post(
            "/mcp",
            headers=headers,
            json={
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {"name": "alma_profile", "arguments": {}},
            },
        )

    assert response.status_code == expected_status
    assert response.json()["error"] == expected_error
    challenge = response.headers["www-authenticate"]
    assert (
        'resource_metadata="https://plugin.example/'
        '.well-known/oauth-protected-resource/mcp"' in challenge
    )
    assert 'scope="alma:read"' in challenge
    assert f'error="{expected_error}"' in challenge
    assert 'error_description="Authorization is required."' in challenge


def test_valid_oauth_reaches_private_tool_and_requests_alma_link() -> None:
    app = create_app(
        _settings(),
        public_client_factory=_PublicClient,
        token_verifier=_TokenVerifier(),
    )

    with TestClient(app, base_url="https://plugin.example") as client:
        response = client.post(
            "/mcp",
            headers={
                "Accept": "application/json, text/event-stream",
                "Authorization": "Bearer valid",
            },
            json={
                "jsonrpc": "2.0",
                "id": 5,
                "method": "tools/call",
                "params": {"name": "alma_profile", "arguments": {}},
            },
        )

    assert response.status_code == 200
    result = response.json()["result"]
    assert result["isError"] is True
    assert result["structuredContent"]["error"]["code"] == "connection_required"
