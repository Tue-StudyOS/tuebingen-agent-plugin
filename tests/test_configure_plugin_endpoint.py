from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
SCRIPT = ROOT / "scripts/configure_plugin_endpoint.py"


def test_configure_plugin_endpoint_updates_manifest_and_skill_dependencies(
    tmp_path: Path,
) -> None:
    (tmp_path / "skills/one/agents").mkdir(parents=True)
    (tmp_path / ".mcp.json").write_text(
        json.dumps(
            {
                "mcpServers": {
                    "tuebingen": {
                        "type": "http",
                        "url": "https://plugin.example/mcp",
                        "oauth_resource": "https://plugin.example/mcp",
                    }
                }
            }
        )
    )
    agent = tmp_path / "skills/one/agents/openai.yaml"
    agent.write_text(
        'dependencies:\n  tools:\n    - value: "tuebingen"\n'
        '      url: "https://plugin.example/mcp"\n'
    )

    result = subprocess.run(  # noqa: S603 - fixed repository script and test inputs
        [
            sys.executable,
            str(SCRIPT),
            "https://studyos.example.edu/mcp",
            "--root",
            str(tmp_path),
        ],
        check=False,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stderr
    server = json.loads((tmp_path / ".mcp.json").read_text())["mcpServers"]["tuebingen"]
    assert server["url"] == "https://studyos.example.edu/mcp"
    assert server["oauth_resource"] == server["url"]
    assert 'url: "https://studyos.example.edu/mcp"' in agent.read_text()


@pytest.mark.parametrize(
    "endpoint",
    (
        "http://studyos.example.edu/mcp",
        "https://user:secret@studyos.example.edu/mcp",
        "https://studyos.example.edu/not-mcp",
        "https://studyos.example.edu/mcp?tenant=one",
    ),
)
def test_configure_plugin_endpoint_rejects_unsafe_urls(
    tmp_path: Path, endpoint: str
) -> None:
    result = subprocess.run(  # noqa: S603 - fixed repository script and test inputs
        [sys.executable, str(SCRIPT), endpoint, "--root", str(tmp_path)],
        check=False,
        capture_output=True,
        text=True,
    )

    assert result.returncode != 0
    assert "HTTPS URL ending exactly in /mcp" in result.stderr
