from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from urllib.parse import urlparse

_AGENT_URL = re.compile(r'(?m)^(\s*url:\s*)"https://[^"\n]+/mcp"\s*$')


def configure_plugin_endpoint(root: Path, endpoint: str) -> None:
    """Set one production MCP endpoint across the plugin and skill dependencies."""

    parsed = urlparse(endpoint)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path != "/mcp"
        or parsed.params
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("endpoint must be an HTTPS URL ending exactly in /mcp")

    config_path = root / ".mcp.json"
    config = json.loads(config_path.read_text())
    server = config["mcpServers"]["tuebingen"]
    server["url"] = endpoint
    server["oauth_resource"] = endpoint
    config_text = json.dumps(config, indent=2) + "\n"

    agents = sorted((root / "skills").glob("*/agents/openai.yaml"))
    if not agents:
        raise ValueError("no skill dependency files found")
    agent_updates: list[tuple[Path, str]] = []
    for agent in agents:
        updated, replacements = _AGENT_URL.subn(rf'\1"{endpoint}"', agent.read_text())
        if replacements != 1:
            raise ValueError(f"expected one MCP dependency URL in {agent}")
        agent_updates.append((agent, updated))

    config_path.write_text(config_text)
    for agent, updated in agent_updates:
        agent.write_text(updated)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Configure the deployed Uni Tuebingen StudyOS MCP endpoint."
    )
    parser.add_argument("endpoint", help="Production HTTPS URL ending in /mcp")
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="Plugin repository root",
    )
    args = parser.parse_args()
    configure_plugin_endpoint(args.root, args.endpoint)


if __name__ == "__main__":
    main()
