"""Credential-free protocol smoke test; the opt-in case uses fake values only."""

from __future__ import annotations

import asyncio
import sys
import tempfile
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from run import PRIVATE, PUBLIC


async def listed(cwd: str, *, enabled: bool) -> set[str]:
    path = Path(__file__).with_name("run.py").resolve()
    env = {"TUE_ENABLE_PRIVATE_READS": "1" if enabled else "0"}
    if enabled:
        env.update(UNI_USERNAME="synthetic-user", UNI_PASSWORD="synthetic-password")  # noqa: S106
    params = StdioServerParameters(
        command=sys.executable,
        args=[str(path)],
        cwd=cwd,
        env=env,
    )
    async with (
        stdio_client(params) as (read, write),
        ClientSession(read, write) as session,
    ):
        await session.initialize()
        return {tool.name for tool in (await session.list_tools()).tools}


async def main() -> None:
    with tempfile.TemporaryDirectory() as work:
        (Path(work) / ".env").write_text(
            "TUE_ENABLE_PRIVATE_READS=1\nUNI_USERNAME=synthetic\nUNI_PASSWORD=synthetic\n",
            encoding="utf-8",
        )
        assert await listed(work, enabled=False) == PUBLIC
        assert await listed(work, enabled=True) == PUBLIC | PRIVATE
    print("Desktop stdio passed: eight public tools and four opt-in private reads.")


if __name__ == "__main__":
    asyncio.run(main())
