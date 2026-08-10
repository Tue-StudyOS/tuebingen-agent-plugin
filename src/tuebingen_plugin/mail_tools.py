from __future__ import annotations

from typing import Annotated, Any, Protocol, cast

from mcp.server import MCPServer
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.types import CallToolResult
from pydantic import AnyHttpUrl, Field
from tue_api_wrapper.config import MailError  # type: ignore[import-untyped]

from tuebingen_plugin.mail_projection import (
    safe_mail_message,
    safe_mailbox,
    safe_mailboxes,
)
from tuebingen_plugin.read_service import (
    READ_ONLY,
    ConnectedReadService,
    TokenProvider,
    tool_meta,
)
from tuebingen_plugin.sessions import AlmaSessionRegistry

MAIL_TOOL_NAMES = ("mail_mailboxes", "mail_mailbox", "mail_message")
_SCOPE = "mail:read"
_DEFAULT_BASE_URL = AnyHttpUrl("https://plugin.example")
Limit = Annotated[int, Field(ge=1, le=50)]
ScanLimit = Annotated[int, Field(ge=1, le=500)]
Mailbox = Annotated[str, Field(min_length=1, max_length=512)]
Uid = Annotated[str, Field(min_length=1, max_length=128)]
Query = Annotated[str, Field(max_length=500)]
Sender = Annotated[str, Field(max_length=320)]


class MailReadClient(Protocol):
    def list_mailboxes(self) -> object: ...

    def fetch_mailbox_summary(self, **kwargs: object) -> object: ...

    def fetch_message_detail(self, uid: str, *, mailbox: str) -> object: ...


def register_mail_tools(
    server: MCPServer[Any],
    *,
    sessions: AlmaSessionRegistry,
    public_base_url: AnyHttpUrl = _DEFAULT_BASE_URL,
    token_provider: TokenProvider = get_access_token,
) -> None:
    service = ConnectedReadService(
        name="mail",
        scope=_SCOPE,
        sessions=sessions,
        token_provider=token_provider,
        public_base_url=public_base_url,
        session_error_types=(MailError,),
    )

    @server.tool(name="mail_mailboxes", annotations=READ_ONLY, meta=tool_meta(_SCOPE))
    async def mailboxes() -> CallToolResult:
        """List the connected University Mail account's folders and unread counts."""
        return await service.call(
            lambda value: safe_mailboxes(cast(MailReadClient, value).list_mailboxes())
        )

    @server.tool(name="mail_mailbox", annotations=READ_ONLY, meta=tool_meta(_SCOPE))
    async def mailbox(
        mailbox: Mailbox = "INBOX",
        limit: Limit = 12,
        unread_only: bool = False,
        query: Query = "",
        sender: Sender = "",
        scan_limit: ScanLimit = 200,
    ) -> CallToolResult:
        """Read a bounded summary of one selected mailbox without changing messages."""
        return await service.call(
            lambda value: safe_mailbox(
                cast(MailReadClient, value).fetch_mailbox_summary(
                    mailbox=mailbox,
                    limit=limit,
                    unread_only=unread_only,
                    query=query,
                    sender=sender,
                    scan_limit=scan_limit,
                )
            )
        )

    @server.tool(name="mail_message", annotations=READ_ONLY, meta=tool_meta(_SCOPE))
    async def message(uid: Uid, mailbox: Mailbox = "INBOX") -> CallToolResult:
        """Read one explicitly selected message as bounded plain text."""
        return await service.call(
            lambda value: safe_mail_message(
                cast(MailReadClient, value).fetch_message_detail(uid, mailbox=mailbox)
            )
        )
