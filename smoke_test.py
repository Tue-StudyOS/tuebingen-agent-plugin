"""Credential-free protocol smoke test; the opt-in case uses fake values only."""

from __future__ import annotations

import asyncio
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from reachability import campus_reachability, probe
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
    target = ("Test", "example.invalid", "/")
    with patch("reachability.HTTPSConnection") as https:
        connection = https.return_value
        for code, expected in (
            (302, "endpoint_reachable"),
            (403, "access_restricted"),
            (503, "temporarily_unavailable"),
        ):
            connection.getresponse.return_value.status = code
            assert probe(target)["status"] == expected
            connection.request.assert_called_with("HEAD", "/")
        connection.request.side_effect = TimeoutError
        assert probe(target)["status"] == "unreachable"
    with patch("reachability.probe", return_value={"status": "endpoint_reachable"}):
        links = campus_reachability()
        assert links["vpn_portal"] == "https://eduvpn.zdv.uni-tuebingen.de/"
        assert links["vpn_client_downloads"] == "https://app.eduvpn.org/"
    print("Desktop stdio passed: nine public tools and four opt-in private reads.")
    print("eduVPN diagnostics passed: reachable, restricted, unavailable, timeout.")


if __name__ == "__main__":
    asyncio.run(main())
