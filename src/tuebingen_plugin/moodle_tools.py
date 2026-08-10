from __future__ import annotations

from typing import Annotated, Any, Literal, Protocol, cast

from mcp.server import MCPServer
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.types import CallToolResult
from pydantic import AnyHttpUrl, Field

from tuebingen_plugin.output_safety import safe_moodle_course
from tuebingen_plugin.read_service import (
    READ_ONLY,
    ConnectedReadService,
    TokenProvider,
    tool_meta,
)
from tuebingen_plugin.sessions import AlmaSessionRegistry

MOODLE_TOOL_NAMES = (
    "moodle_dashboard",
    "moodle_calendar",
    "moodle_courses",
    "moodle_course",
    "moodle_grades",
    "moodle_notifications",
    "moodle_categories",
    "moodle_messages",
)
_SCOPE = "moodle:read"
_DEFAULT_BASE_URL = AnyHttpUrl("https://plugin.example")
Limit = Annotated[int, Field(ge=1, le=100)]
Days = Annotated[int, Field(ge=1, le=365)]
Offset = Annotated[int, Field(ge=0, le=10_000)]
CourseId = Annotated[int, Field(ge=1)]
Classification = Literal["all", "inprogress", "future", "past", "favourites"]


class MoodleReadClient(Protocol):
    def fetch_category_page(self, category_id: int | None = None) -> object: ...

    def fetch_dashboard(
        self, *, event_limit: int, course_limit: int, recent_limit: int
    ) -> object: ...

    def fetch_calendar(self, *, days: int, limit: int) -> object: ...

    def fetch_enrolled_courses(
        self, *, classification: str, limit: int, offset: int
    ) -> object: ...

    def fetch_course_detail(self, course_id: int) -> object: ...

    def fetch_grades(self) -> object: ...

    def fetch_notifications(self) -> object: ...

    def fetch_messages(self) -> object: ...


def register_moodle_tools(
    server: MCPServer[Any],
    *,
    sessions: AlmaSessionRegistry,
    public_base_url: AnyHttpUrl = _DEFAULT_BASE_URL,
    token_provider: TokenProvider = get_access_token,
) -> None:
    service = ConnectedReadService(
        name="moodle",
        scope=_SCOPE,
        sessions=sessions,
        token_provider=token_provider,
        public_base_url=public_base_url,
    )

    @server.tool(name="moodle_dashboard", annotations=READ_ONLY, meta=tool_meta(_SCOPE))
    async def dashboard(
        event_limit: Limit = 6,
        course_limit: Limit = 12,
        recent_limit: Limit = 9,
    ) -> CallToolResult:
        """Read Moodle's dashboard events, courses, and recent items."""
        return await service.call(
            lambda value: cast(MoodleReadClient, value).fetch_dashboard(
                event_limit=event_limit,
                course_limit=course_limit,
                recent_limit=recent_limit,
            )
        )

    @server.tool(name="moodle_calendar", annotations=READ_ONLY, meta=tool_meta(_SCOPE))
    async def calendar(days: Days = 30, limit: Limit = 50) -> CallToolResult:
        """Read upcoming Moodle calendar items for a bounded date window."""
        return await service.call(
            lambda value: cast(MoodleReadClient, value).fetch_calendar(
                days=days, limit=limit
            )
        )

    @server.tool(name="moodle_courses", annotations=READ_ONLY, meta=tool_meta(_SCOPE))
    async def courses(
        classification: Classification = "all",
        limit: Limit = 24,
        offset: Offset = 0,
    ) -> CallToolResult:
        """List the connected user's Moodle courses without enrolling or mutating."""
        return await service.call(
            lambda value: cast(MoodleReadClient, value).fetch_enrolled_courses(
                classification=classification, limit=limit, offset=offset
            )
        )

    @server.tool(name="moodle_course", annotations=READ_ONLY, meta=tool_meta(_SCOPE))
    async def course(course_id: CourseId) -> CallToolResult:
        """Read one explicitly selected Moodle course page."""
        return await service.call(
            lambda value: safe_moodle_course(
                cast(MoodleReadClient, value).fetch_course_detail(course_id)
            )
        )

    @server.tool(name="moodle_grades", annotations=READ_ONLY, meta=tool_meta(_SCOPE))
    async def grades() -> CallToolResult:
        """Read Moodle's raw grade-overview records without inferring outcomes."""
        return await service.call(
            lambda value: cast(MoodleReadClient, value).fetch_grades()
        )

    @server.tool(name="moodle_notifications", annotations=READ_ONLY, meta=tool_meta(_SCOPE))
    async def notifications() -> CallToolResult:
        """Read the connected user's Moodle notifications."""
        return await service.call(
            lambda value: cast(MoodleReadClient, value).fetch_notifications()
        )

    @server.tool(name="moodle_categories", annotations=READ_ONLY, meta=tool_meta(_SCOPE))
    async def categories(category_id: int | None = None) -> CallToolResult:
        """Read the Moodle course-category tree or one selected category."""
        return await service.call(
            lambda value: cast(MoodleReadClient, value).fetch_category_page(category_id)
        )

    @server.tool(name="moodle_messages", annotations=READ_ONLY, meta=tool_meta(_SCOPE))
    async def messages() -> CallToolResult:
        """Read the linked Moodle message overview."""
        return await service.call(
            lambda value: cast(MoodleReadClient, value).fetch_messages()
        )
