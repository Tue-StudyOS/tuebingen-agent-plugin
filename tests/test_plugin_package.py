from __future__ import annotations

import json
from pathlib import Path

import yaml

ROOT = Path(__file__).parents[1]


def test_plugin_manifest_points_to_real_components() -> None:
    manifest = json.loads((ROOT / ".codex-plugin/plugin.json").read_text())

    assert manifest["name"] == "tuebingen-agent-plugin"
    assert manifest["version"] == "0.5.0"
    assert manifest["license"] == "Apache-2.0"
    assert (ROOT / manifest["skills"]).is_dir()
    assert (ROOT / manifest["mcpServers"]).is_file()


def test_remote_mcp_configuration_never_invokes_local_code() -> None:
    config = json.loads((ROOT / ".mcp.json").read_text())
    server = config["mcpServers"]["tuebingen"]

    assert server["type"] == "http"
    assert server["url"].startswith("https://")
    assert server["oauth_resource"] == server["url"]
    assert "command" not in server
    assert "env" not in server


def test_bundled_skills_have_valid_metadata_and_remote_dependency() -> None:
    skills = sorted((ROOT / "skills").glob("*/SKILL.md"))
    assert len(skills) == 4

    for skill in skills:
        text = skill.read_text()
        _, frontmatter, _ = text.split("---", 2)
        metadata = yaml.safe_load(frontmatter)
        assert metadata["name"] == skill.parent.name
        assert metadata["description"]

        agent = yaml.safe_load((skill.parent / "agents/openai.yaml").read_text())
        dependency = agent["dependencies"]["tools"][0]
        assert dependency["value"] == "tuebingen"
        assert dependency["url"].startswith("https://")


def test_production_source_has_no_local_credential_fallback() -> None:
    source = "\n".join(path.read_text() for path in (ROOT / "src").rglob("*.py"))

    assert ".env.local" not in source
    assert "UniversityCredentials" not in source
    assert "from_env(" not in source


def test_campus_skill_routes_all_campus_logistics_tools() -> None:
    skill = (ROOT / "skills/tuebingen-campus-discovery/SKILL.md").read_text()

    for tool_name in (
        "public_canteen",
        "public_buildings",
        "public_building",
        "public_room_resources",
        "public_room_resource",
        "public_room_availability",
    ):
        assert f"`{tool_name}`" in skill
