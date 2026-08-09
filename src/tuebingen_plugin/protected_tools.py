from __future__ import annotations

import json
from typing import Any

from mcp.server.auth.middleware.bearer_auth import AuthenticatedUser
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

_MAX_REQUEST_BYTES = 1024 * 1024


class ProtectedToolAuthMiddleware:
    """Enforce per-tool OAuth at the HTTP boundary while leaving public tools open."""

    def __init__(
        self,
        app: ASGIApp,
        *,
        protected_tools: frozenset[str],
        required_scope: str,
        resource_metadata_url: str,
    ) -> None:
        self._app = app
        self._protected_tools = protected_tools
        self._required_scope = required_scope
        self._resource_metadata_url = resource_metadata_url

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if not _is_mcp_post(scope):
            await self._app(scope, receive, send)
            return

        body, too_large = await _read_body(receive)
        if too_large:
            await JSONResponse({"error": "request_too_large"}, status_code=413)(
                scope, receive, send
            )
            return
        replay = _replay(body, receive)
        if not _calls_protected_tool(body, self._protected_tools):
            await self._app(scope, replay, send)
            return

        user = scope.get("user")
        auth = scope.get("auth")
        scopes = getattr(auth, "scopes", ())
        if not isinstance(user, AuthenticatedUser):
            await self._reject(scope, replay, send, status_code=401)
            return
        if self._required_scope not in scopes:
            await self._reject(scope, replay, send, status_code=403)
            return
        await self._app(scope, replay, send)

    async def _reject(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
        *,
        status_code: int,
    ) -> None:
        challenge = (
            f'Bearer resource_metadata="{self._resource_metadata_url}", '
            f'scope="{self._required_scope}"'
        )
        error = "invalid_token"
        if status_code == 403:
            error = "insufficient_scope"
            challenge = f'{challenge}, error="{error}"'
        response = JSONResponse(
            {"error": error, "error_description": "Authorization is required."},
            status_code=status_code,
            headers={"WWW-Authenticate": challenge, "Cache-Control": "no-store"},
        )
        await response(scope, receive, send)


def _is_mcp_post(scope: Scope) -> bool:
    return (
        scope["type"] == "http"
        and scope.get("method") == "POST"
        and scope.get("path") in {"/mcp", "/mcp/"}
    )


async def _read_body(receive: Receive) -> tuple[bytes, bool]:
    chunks: list[bytes] = []
    size = 0
    while True:
        message = await receive()
        if message["type"] == "http.disconnect":
            break
        chunk = message.get("body", b"")
        size += len(chunk)
        if size > _MAX_REQUEST_BYTES:
            return b"", True
        chunks.append(chunk)
        if not message.get("more_body", False):
            break
    return b"".join(chunks), False


def _replay(body: bytes, receive: Receive) -> Receive:
    sent = False

    async def replay() -> Message:
        nonlocal sent
        if not sent:
            sent = True
            return {"type": "http.request", "body": body, "more_body": False}
        return await receive()

    return replay


def _calls_protected_tool(body: bytes, protected_tools: frozenset[str]) -> bool:
    try:
        payload: Any = json.loads(body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return False
    messages = payload if isinstance(payload, list) else [payload]
    return any(
        isinstance(message, dict)
        and message.get("method") == "tools/call"
        and isinstance(message.get("params"), dict)
        and message["params"].get("name") in protected_tools
        for message in messages
    )
