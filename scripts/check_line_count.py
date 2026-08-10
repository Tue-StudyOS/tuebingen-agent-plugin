#!/usr/bin/env python3
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).parents[1]
MAX_LINES = 300


def main() -> None:
    oversized: list[str] = []
    for folder in ("src", "tests", "scripts"):
        for path in sorted((ROOT / folder).rglob("*.py")):
            count = len(path.read_text(encoding="utf-8").splitlines())
            if count > MAX_LINES:
                oversized.append(f"{path.relative_to(ROOT)}: {count} lines")
    if oversized:
        raise SystemExit("Files exceed 300 lines:\n" + "\n".join(oversized))
    print("Python line-count check passed.")


if __name__ == "__main__":
    main()
