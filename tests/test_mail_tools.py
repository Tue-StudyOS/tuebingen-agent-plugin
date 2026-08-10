from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest
from mcp.server import MCPServer
from mcp.server.auth.provider import AccessToken

from tuebingen_plugin.mail_tools import MAIL_TOOL_NAMES, register_mail_tools
from tuebingen_plugin.sessions import AlmaSessionRegistry


class _MailClient:
    def list_mailboxes(self) -> tuple[object, ...]:
        return (
            SimpleNamespace(
                name="INBOX",
                label="Inbox",
                special_use="inbox",
                message_count=18,
                unread_count=2,
            ),
        )

    def fetch_mailbox_summary(self, **kwargs: object) -> object:
        return SimpleNamespace(
            account="zxabc12",
            mailbox=kwargs["mailbox"],
            unread_count=2,
            messages=(
                SimpleNamespace(
                    uid="42",
                    subject="Research colloquium",
                    from_name="Ada Lovelace",
                    from_address="ada@example.edu",
                    received_at="2026-08-10T09:00:00+02:00",
                    preview="The colloquium begins at noon.",
                    is_unread=True,
                    is_approved_broadcast=False,
                    html="<img src='https://tracker.example/pixel'>",
                    raw_headers={"Authentication-Results": "secret"},
                ),
            ),
        )

    def fetch_message_detail(self, uid: str, *, mailbox: str) -> object:
        return SimpleNamespace(
            uid=uid,
            mailbox=mailbox,
            subject="Research colloquium",
            from_name="Ada Lovelace",
            from_address="ada@example.edu",
            to_recipients=("student@uni-tuebingen.de",),
            cc_recipients=(),
            received_at="2026-08-10T09:00:00+02:00",
            preview="The colloquium begins at noon.",
            body_text="Plain-text details.",
            attachment_names=("agenda.pdf",),
            is_unread=True,
            is_approved_broadcast=False,
            attachment_bytes=b"private",
            action_url="https://mail.example/move?token=secret",
        )


def _token() -> AccessToken:
    return AccessToken(
        token="synthetic-token",  # noqa: S106
        client_id="agent",
        subject="student",
        scopes=["mail:read"],
    )


@pytest.fixture
def server() -> MCPServer[Any]:
    instance = MCPServer("mail")
    sessions = AlmaSessionRegistry(300, service_name="Mail")
    sessions.put("student", _MailClient())
    register_mail_tools(instance, sessions=sessions, token_provider=_token)
    return instance


@pytest.mark.asyncio
async def test_mail_tools_are_read_only_and_mail_scoped(server: MCPServer[Any]) -> None:
    tools = {item.name: item for item in await server.list_tools()}

    assert set(tools) == set(MAIL_TOOL_NAMES)
    for tool in tools.values():
        assert tool.meta["securitySchemes"] == [{"type": "oauth2", "scopes": ["mail:read"]}]
        assert tool.annotations.read_only_hint is True
        assert tool.annotations.destructive_hint is False
    assert "mail_move_message" not in tools


@pytest.mark.asyncio
async def test_mailbox_tools_project_only_bounded_safe_fields(
    server: MCPServer[Any],
) -> None:
    mailboxes = await server.call_tool("mail_mailboxes", {})
    mailbox = await server.call_tool(
        "mail_mailbox",
        {
            "mailbox": "INBOX",
            "limit": 5,
            "unread_only": True,
            "query": "colloquium",
            "sender": "Ada",
        },
    )

    assert mailboxes.structured_content["data"] == [
        {
            "name": "INBOX",
            "label": "Inbox",
            "special_use": "inbox",
            "message_count": 18,
            "unread_count": 2,
        }
    ]
    data = mailbox.structured_content["data"]
    assert "account" not in data
    assert data["mailbox"] == "INBOX"
    assert data["messages"][0]["uid"] == "42"
    rendered = str(data)
    assert "tracker.example" not in rendered
    assert "raw_headers" not in rendered


@pytest.mark.asyncio
async def test_selected_message_exposes_plain_text_without_active_content(
    server: MCPServer[Any],
) -> None:
    result = await server.call_tool("mail_message", {"uid": "42", "mailbox": "INBOX"})

    data = result.structured_content["data"]
    assert data["body_text"] == "Plain-text details."
    assert data["attachment_names"] == ["agenda.pdf"]
    rendered = str(data)
    assert "attachment_bytes" not in rendered
    assert "action_url" not in rendered
    assert "token=secret" not in rendered
