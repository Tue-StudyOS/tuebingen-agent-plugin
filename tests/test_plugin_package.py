from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).parents[1]


def test_plugin_manifest_points_to_real_components() -> None:
    manifest = json.loads((ROOT / ".codex-plugin/plugin.json").read_text())

    assert manifest["name"] == "tuebingen-agent-plugin"
    assert manifest["version"] == "0.1.0"
    assert manifest["license"] == "Apache-2.0"
    assert (ROOT / manifest["skills"]).is_dir()
    assert (ROOT / manifest["mcpServers"]).is_file()


def test_remote_mcp_configuration_never_invokes_local_code() -> None:
    config = json.loads((ROOT / ".mcp.json").read_text())
    server = config["mcpServers"]["tuebingen"]

    assert server["type"] == "http"
    assert server["url"].startswith("https://")
    assert "command" not in server
    assert "env" not in server
