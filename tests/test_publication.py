from __future__ import annotations

from starlette.testclient import TestClient

from tuebingen_plugin.config import Settings
from tuebingen_plugin.server import create_app


def _settings(**updates: object) -> Settings:
    return Settings(
        public_base_url="https://plugin.example",
        allowed_hosts="plugin.example,testserver",
        allowed_origins="https://plugin.example",
        **updates,
    )


def test_openai_domain_challenge_is_public_and_not_cached() -> None:
    app = create_app(_settings(openai_apps_challenge="openai-apps-domain-check_123"))

    with TestClient(app, base_url="https://plugin.example") as client:
        response = client.get("/.well-known/openai-apps-challenge")

    assert response.status_code == 200
    assert response.text == "openai-apps-domain-check_123"
    assert response.headers["content-type"].startswith("text/plain")
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-content-type-options"] == "nosniff"


def test_openai_domain_challenge_is_absent_until_configured() -> None:
    app = create_app(_settings())

    with TestClient(app, base_url="https://plugin.example") as client:
        response = client.get("/.well-known/openai-apps-challenge")

    assert response.status_code == 404
    assert response.headers["cache-control"] == "no-store"


def test_every_published_tool_has_read_only_submission_annotations() -> None:
    app = create_app(_settings())

    with TestClient(app, base_url="https://plugin.example") as client:
        response = client.post(
            "/mcp",
            headers={"Accept": "application/json, text/event-stream"},
            json={"jsonrpc": "2.0", "id": 6, "method": "tools/list", "params": {}},
        )

    assert response.status_code == 200
    tools = response.json()["result"]["tools"]
    assert tools
    for tool in tools:
        annotations = tool["annotations"]
        assert annotations["readOnlyHint"] is True, tool["name"]
        assert annotations["openWorldHint"] is False, tool["name"]
        assert annotations["destructiveHint"] is False, tool["name"]
