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
from tue_api_wrapper.ilias_quizzes import IliasQuiz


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
        tools = {tool.name: tool for tool in (await session.list_tools()).tools}
        assert ("ilias_quiz_status" in tools) == enabled
        if enabled:
            quiz = tools["ilias_quiz_status"]
            assert quiz.annotations is not None
            assert quiz.annotations.readOnlyHint is True
            assert quiz.annotations.destructiveHint is False
            assert list(quiz.inputSchema["properties"]) == ["quiz_id"]
            invalid = await session.call_tool("ilias_quiz_status", {"quiz_id": 0})
            assert invalid.isError, "An invalid ref_id must fail before contacting ILIAS"
        return set(tools)


def check_quiz_status() -> None:
    from quiz_status import ilias_quiz_status

    with patch("quiz_status.TuebingenAuthenticatedClient") as authenticated, patch(
        "quiz_status.UniversityCredentials.from_env"
    ) as credentials:
        client = authenticated.return_value
        for attempts, status in (
            (1, "recorded_attempt"),
            (0, "no_attempt"),
            (None, "status_unavailable"),
        ):
            client.ilias.quiz.return_value = IliasQuiz(
                "Example quiz", "https://example.invalid/private", "Tomorrow", None, attempts
            )
            result = ilias_quiz_status(12345)
            assert result == {
                "title": "Example quiz",
                "url": "https://ovidius.uni-tuebingen.de/goto.php/tst/12345",
                "opens_at": "Tomorrow",
                "closes_at": None,
                "completed_attempts": attempts,
                "status": status,
            }
            client.ilias.quiz.assert_called_with("12345")
            client.close.assert_called()
            credentials.assert_called_with("/dev/null")


async def main() -> None:
    with tempfile.TemporaryDirectory() as work:
        (Path(work) / ".env").write_text(
            "TUE_ENABLE_PRIVATE_READS=1\nUNI_USERNAME=synthetic\nUNI_PASSWORD=synthetic\n",
            encoding="utf-8",
        )
        assert await listed(work, enabled=False) == PUBLIC
        assert await listed(work, enabled=True) == PUBLIC | PRIVATE
    check_quiz_status()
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
    print("Desktop stdio passed: nine public tools and five opt-in private reads.")
    print("eduVPN diagnostics passed: reachable, restricted, unavailable, timeout.")


if __name__ == "__main__":
    asyncio.run(main())
