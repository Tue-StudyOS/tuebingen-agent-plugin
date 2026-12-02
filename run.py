"""Start the development preview's allowlisted, local stdio server."""

from __future__ import annotations

import asyncio
import os

from mcp.types import ToolAnnotations
from reachability import campus_reachability
from tue_api_wrapper.mcp_server import create_mcp_server

PUBLIC = frozenset(
    {
        "campus_reachability",
        "public_alma_current_lectures",
        "public_alma_program_filters",
        "public_alma_search_modules",
        "public_alma_search_program",
        "public_campus_canteens",
        "public_campus_events",
        "public_campus_seat_availability",
        "public_timms_search",
    }
)
PRIVATE = frozenset(
    {
        "study_alma_exams",
        "study_ilias_assignment_deadlines",
        "study_radar_read",
        "study_timetable",
    }
)


def main() -> None:
    private_reads = os.environ.get("TUE_ENABLE_PRIVATE_READS") == "1"
    if not private_reads:
        os.environ.pop("UNI_USERNAME", None)
        os.environ.pop("UNI_PASSWORD", None)
    if private_reads and not all(
        os.environ.get(key) for key in ("UNI_USERNAME", "UNI_PASSWORD")
    ):
        raise SystemExit(
            "Private reads need explicit local setup. Start without "
            "TUE_ENABLE_PRIVATE_READS for public tools. Never paste credentials in chat."
        )
    groups = ("public", "study") if private_reads else ("public",)
    # The explicit path prevents discovery of a project or user's dotenv file.
    server = create_mcp_server(env_file="/dev/null", services=groups)
    server.add_tool(
        campus_reachability,
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=False,
        ),
    )
    allowed = PUBLIC | PRIVATE if private_reads else PUBLIC
    present = {tool.name for tool in asyncio.run(server.list_tools())}
    if not allowed <= present:
        raise SystemExit("Local wrapper tool contract changed; refusing to start.")
    for name in sorted(present - allowed):
        server.remove_tool(name)
    server.run("stdio")


if __name__ == "__main__":
    main()
