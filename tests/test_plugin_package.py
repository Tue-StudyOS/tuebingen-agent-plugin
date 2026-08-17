from __future__ import annotations

import json
import tomllib
from pathlib import Path

import yaml

from tuebingen_plugin.alma_constants import ALMA_TOOL_NAMES
from tuebingen_plugin.discovery_tools import DISCOVERY_TOOL_NAMES
from tuebingen_plugin.ilias_tools import ILIAS_TOOL_NAMES
from tuebingen_plugin.mail_tools import MAIL_TOOL_NAMES
from tuebingen_plugin.moodle_tools import MOODLE_TOOL_NAMES
from tuebingen_plugin.ppi_tools import PPI_TOOL_NAMES
from tuebingen_plugin.public_tools import PUBLIC_TOOL_NAMES

ROOT = Path(__file__).parents[1]


def test_plugin_manifest_points_to_real_components() -> None:
    manifest = json.loads((ROOT / ".codex-plugin/plugin.json").read_text())

    assert manifest["name"] == "tuebingen-agent-plugin"
    assert manifest["version"] == "0.7.0"
    assert manifest["license"] == "Apache-2.0"
    assert (ROOT / manifest["skills"]).is_dir()
    assert (ROOT / manifest["mcpServers"]).is_file()


def test_plugin_manifest_is_unofficial_and_submission_complete() -> None:
    manifest = json.loads((ROOT / ".codex-plugin/plugin.json").read_text())
    interface = manifest["interface"]

    assert manifest["author"]["name"] == "Sebastian Boehler"
    assert "unofficial" in manifest["description"].lower()
    assert "unofficial" in interface["longDescription"].lower()
    assert interface["displayName"] == "Uni Tuebingen StudyOS"
    assert interface["developerName"] == "Sebastian Boehler"
    assert interface["termsOfServiceURL"].endswith("/TERMS.md")
    assert len(interface["defaultPrompt"]) <= 3
    assert all(len(prompt) <= 128 for prompt in interface["defaultPrompt"])
    for asset_name in ("composerIcon", "logo", "logoDark"):
        assert (ROOT / interface[asset_name]).is_file()


def test_publication_documents_and_self_host_template_are_bundled() -> None:
    required = (
        "PRIVACY.md",
        "SECURITY.md",
        "SUPPORT.md",
        "TERMS.md",
        "docs/publication/submission.md",
        "docs/publication/reviewer-tests.md",
        "deploy/compose.yaml",
        "deploy/Caddyfile",
        "deploy/.env.production.example",
    )

    for relative_path in required:
        assert (ROOT / relative_path).is_file(), relative_path


def test_container_entrypoint_does_not_need_a_writable_uv_cache() -> None:
    dockerfile = (ROOT / "Dockerfile").read_text()

    assert 'CMD ["/app/.venv/bin/tuebingen-plugin"]' in dockerfile
    assert 'CMD ["uv", "run"' not in dockerfile


def test_remote_mcp_configuration_never_invokes_local_code() -> None:
    config = json.loads((ROOT / ".mcp.json").read_text())
    server = config["mcpServers"]["tuebingen"]

    assert server["type"] == "http"
    assert server["url"].startswith("https://")
    assert server["oauth_resource"] == server["url"]
    assert server["scopes"] == [
        "alma:read",
        "ilias:read",
        "moodle:read",
        "mail:read",
        "ppi:read",
    ]
    assert ".fly.dev" not in server["url"]
    assert "command" not in server
    assert "env" not in server


def test_bundled_skills_have_valid_metadata_and_remote_dependency() -> None:
    config = json.loads((ROOT / ".mcp.json").read_text())
    endpoint = config["mcpServers"]["tuebingen"]["url"]
    skills = sorted((ROOT / "skills").glob("*/SKILL.md"))
    assert len(skills) == 8

    for skill in skills:
        text = skill.read_text()
        _, frontmatter, _ = text.split("---", 2)
        metadata = yaml.safe_load(frontmatter)
        assert metadata["name"] == skill.parent.name
        assert metadata["description"]

        agent = yaml.safe_load((skill.parent / "agents/openai.yaml").read_text())
        dependency = agent["dependencies"]["tools"][0]
        assert dependency["value"] == "tuebingen"
        assert dependency["url"] == endpoint


def test_production_source_has_no_local_credential_fallback() -> None:
    source = "\n".join(path.read_text() for path in (ROOT / "src").rglob("*.py"))

    assert ".env.local" not in source
    assert "UniversityCredentials" not in source
    assert "from_env(" not in source


def test_campus_skill_routes_all_campus_logistics_tools() -> None:
    skill = (ROOT / "skills/tuebingen-campus-discovery/SKILL.md").read_text()

    for tool_name in set(PUBLIC_TOOL_NAMES) - {"public_course_discovery"}:
        assert f"`{tool_name}`" in skill
    assert "For research talks, start with `public_talks`" in skill


def test_private_skills_route_every_authenticated_read_tool() -> None:
    academic = (ROOT / "skills/tuebingen-academic-progress/SKILL.md").read_text()
    documents = (ROOT / "skills/tuebingen-official-documents/SKILL.md").read_text()
    learning = (ROOT / "skills/tuebingen-learning-services/SKILL.md").read_text()

    for tool_name in ALMA_TOOL_NAMES:
        assert f"`{tool_name}`" in academic or f"`{tool_name}`" in documents
    for tool_name in (*ILIAS_TOOL_NAMES, *MOODLE_TOOL_NAMES):
        assert f"`{tool_name}`" in learning


def test_new_connector_skills_route_each_tool_exactly_once() -> None:
    skill_texts = {
        path.parent.name: path.read_text() for path in (ROOT / "skills").glob("*/SKILL.md")
    }

    expected = {
        "tuebingen-course-discovery": DISCOVERY_TOOL_NAMES,
        "tuebingen-mail": MAIL_TOOL_NAMES,
        "tuebingen-ppi": PPI_TOOL_NAMES,
    }
    for skill_name, tool_names in expected.items():
        for tool_name in tool_names:
            marker = f"`{tool_name}`"
            assert marker in skill_texts[skill_name]
            assert sum(text.count(marker) for text in skill_texts.values()) == 1


def test_daily_brief_orchestrates_existing_skills_without_claiming_more_tools() -> None:
    brief = (ROOT / "skills/tuebingen-daily-brief/SKILL.md").read_text()

    for skill_name in (
        "tuebingen-academic-progress",
        "tuebingen-campus-discovery",
        "tuebingen-learning-services",
        "tuebingen-mail",
    ):
        assert f"`${skill_name}`" in brief
    assert "only when the user explicitly includes Mail" in brief
    assert "Do not fetch official documents or PPI archives" in brief


def test_release_versions_and_wrapper_pin_are_in_sync() -> None:
    manifest = json.loads((ROOT / ".codex-plugin/plugin.json").read_text())
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]

    assert manifest["version"] == project["version"] == "0.7.0"
    assert "tue-api-wrapper==0.4.1" in project["dependencies"]


def test_skills_and_tool_constants_do_not_expose_write_methods() -> None:
    skills = "\n".join(path.read_text() for path in (ROOT / "skills").glob("*/SKILL.md"))
    tool_names = {
        *ALMA_TOOL_NAMES,
        *ILIAS_TOOL_NAMES,
        *MOODLE_TOOL_NAMES,
        *MAIL_TOOL_NAMES,
        *PPI_TOOL_NAMES,
        *PUBLIC_TOOL_NAMES,
    }

    for name in (
        "mail_move_message",
        "ppi_signup",
        "ppi_borrow_lecture",
        "ppi_request_tokens",
    ):
        assert name not in tool_names
        assert f"`{name}`" not in skills
