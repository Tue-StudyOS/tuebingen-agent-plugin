#!/usr/bin/env python3
from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml


def validate(skill: Path) -> None:
    content = (skill / "SKILL.md").read_text(encoding="utf-8")
    match = re.match(r"^---\n(.*?)\n---", content, re.DOTALL)
    if match is None:
        raise ValueError("SKILL.md needs YAML frontmatter")
    metadata = yaml.safe_load(match.group(1))
    if not isinstance(metadata, dict) or set(metadata) != {"name", "description"}:
        raise ValueError("frontmatter must contain only name and description")
    if metadata["name"] != skill.name or not re.fullmatch(r"[a-z0-9-]+", skill.name):
        raise ValueError("skill name must match its hyphen-case folder")
    if not isinstance(metadata["description"], str) or not metadata["description"].strip():
        raise ValueError("skill description must be non-empty")
    agent = yaml.safe_load((skill / "agents/openai.yaml").read_text(encoding="utf-8"))
    prompt = agent["interface"]["default_prompt"]
    if f"${skill.name}" not in prompt:
        raise ValueError("default_prompt must explicitly mention the skill")
    dependency = agent["dependencies"]["tools"][0]
    if dependency["type"] != "mcp" or dependency["value"] != "tuebingen":
        raise ValueError("skill must depend on the tuebingen MCP server")


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: validate_skill.py <skill-directory>")
    skill = Path(sys.argv[1])
    validate(skill)
    print(f"Skill validation passed: {skill}")


if __name__ == "__main__":
    main()
