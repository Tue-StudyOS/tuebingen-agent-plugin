from __future__ import annotations

from typing import Annotated, Any, Protocol, cast

from mcp.server import MCPServer
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.types import CallToolResult
from pydantic import AnyHttpUrl, Field

from tuebingen_plugin.read_service import (
    READ_ONLY,
    ConnectedReadService,
    TokenProvider,
    tool_meta,
)
from tuebingen_plugin.sessions import AlmaSessionRegistry
from tuebingen_plugin.url_safety import require_ilias_target

ILIAS_TOOL_NAMES = (
    "ilias_root",
    "ilias_memberships",
    "ilias_tasks",
    "ilias_assignment_deadlines",
    "ilias_content",
    "ilias_forum_topics",
    "ilias_exercise_assignments",
    "ilias_course_assignments",
)
_SCOPE = "ilias:read"
_DEFAULT_BASE_URL = AnyHttpUrl("https://plugin.example")
Limit = Annotated[int, Field(ge=1, le=100)]
Target = Annotated[str, Field(min_length=1, max_length=2048)]


class IliasReadClient(Protocol):
    def fetch_root_page(self) -> object: ...

    def fetch_membership_overview(self) -> object: ...

    def fetch_task_overview(self) -> object: ...

    def fetch_assignment_deadlines(
        self, *, course_limit: int, assignment_limit: int
    ) -> object: ...

    def fetch_content_page(self, target: str) -> object: ...

    def fetch_forum_topics(self, target: str) -> object: ...

    def fetch_exercise_assignments(self, target: str) -> object: ...

    def fetch_course_assignments(self, target: str) -> object: ...


def register_ilias_tools(
    server: MCPServer[Any],
    *,
    sessions: AlmaSessionRegistry,
    public_base_url: AnyHttpUrl = _DEFAULT_BASE_URL,
    token_provider: TokenProvider = get_access_token,
) -> None:
    service = ConnectedReadService(
        name="ilias",
        scope=_SCOPE,
        sessions=sessions,
        token_provider=token_provider,
        public_base_url=public_base_url,
    )

    @server.tool(name="ilias_root", annotations=READ_ONLY, meta=tool_meta(_SCOPE))
    async def root() -> CallToolResult:
        """Read the linked ILIAS dashboard navigation."""
        return await service.call(
            lambda value: cast(IliasReadClient, value).fetch_root_page()
        )

    @server.tool(name="ilias_memberships", annotations=READ_ONLY, meta=tool_meta(_SCOPE))
    async def memberships() -> CallToolResult:
        """List the connected user's ILIAS courses and groups."""
        return await service.call(
            lambda value: cast(IliasReadClient, value).fetch_membership_overview()
        )

    @server.tool(name="ilias_tasks", annotations=READ_ONLY, meta=tool_meta(_SCOPE))
    async def tasks() -> CallToolResult:
        """Read the connected user's current ILIAS task overview."""
        return await service.call(
            lambda value: cast(IliasReadClient, value).fetch_task_overview()
        )

    @server.tool(
        name="ilias_assignment_deadlines",
        annotations=READ_ONLY,
        meta=tool_meta(_SCOPE),
    )
    async def assignment_deadlines(
        course_limit: Limit = 20, assignment_limit: Limit = 50
    ) -> CallToolResult:
        """Read ILIAS assignment deadlines across a bounded set of courses."""
        return await service.call(
            lambda value: cast(IliasReadClient, value).fetch_assignment_deadlines(
                course_limit=course_limit, assignment_limit=assignment_limit
            )
        )

    @server.tool(name="ilias_content", annotations=READ_ONLY, meta=tool_meta(_SCOPE))
    async def content(target: Target) -> CallToolResult:
        """Read one explicitly selected ILIAS course or content page."""
        safe_target = require_ilias_target(target)
        return await service.call(
            lambda value: cast(IliasReadClient, value).fetch_content_page(safe_target)
        )

    async def targeted(target: Target, operation: str) -> CallToolResult:
        safe_target = require_ilias_target(target)

        def load(value: object) -> object:
            client = cast(IliasReadClient, value)
            if operation == "forum":
                return client.fetch_forum_topics(safe_target)
            if operation == "exercise":
                return client.fetch_exercise_assignments(safe_target)
            return client.fetch_course_assignments(safe_target)

        return await service.call(load)

    @server.tool(name="ilias_forum_topics", annotations=READ_ONLY, meta=tool_meta(_SCOPE))
    async def forum_topics(target: Target) -> CallToolResult:
        """Read forum topics from one explicitly selected ILIAS course."""
        return await targeted(target, "forum")

    @server.tool(
        name="ilias_exercise_assignments",
        annotations=READ_ONLY,
        meta=tool_meta(_SCOPE),
    )
    async def exercise_assignments(target: Target) -> CallToolResult:
        """Read exercise assignments from one explicitly selected ILIAS course."""
        return await targeted(target, "exercise")

    @server.tool(
        name="ilias_course_assignments",
        annotations=READ_ONLY,
        meta=tool_meta(_SCOPE),
    )
    async def course_assignments(target: Target) -> CallToolResult:
        """Read detailed assignments for one explicitly selected ILIAS course."""
        return await targeted(target, "course")
