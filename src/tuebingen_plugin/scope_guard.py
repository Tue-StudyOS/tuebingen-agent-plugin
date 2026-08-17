from __future__ import annotations

import json
from collections.abc import Awaitable, Callable, Mapping

from mcp.server.auth.middleware.bearer_auth import AuthenticatedUser
from mcp.server.auth.provider import AccessToken
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from tuebingen_plugin.alma_constants import ALMA_TOOL_NAMES
from tuebingen_plugin.ilias_tools import ILIAS_TOOL_NAMES
from tuebingen_plugin.mail_tools import MAIL_TOOL_NAMES
from tuebingen_plugin.moodle_tools import MOODLE_TOOL_NAMES
from tuebingen_plugin.ppi_tools import PPI_TOOL_NAMES

TokenInvalidator = Callable[[AccessToken], Awaitable[None]]


class McpToolScopeGuard:
    """Expose private-tool OAuth failures at the HTTP transport boundary."""

    def __init__(
        self,
        app: ASGIApp,
        *,
        tool_scopes: Mapping[str, str],
        resource_metadata_url: str,
        invalidate_token: TokenInvalidator,
    ) -> None:
        self._app = app
        self._tool_scopes = dict(tool_scopes)
        self._resource_metadata_url = resource_metadata_url
        self._invalidate_token = invalidate_token

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if not _is_mcp_post(scope):
            await self._app(scope, receive, send)
            return
        body = await _read_body(receive)
        required_scope = _required_scope(body, self._tool_scopes)
        if required_scope is None:
            await self._app(scope, _replay(body, receive), send)
            return
        user = scope.get("user")
        if not isinstance(user, AuthenticatedUser):
            await self._reject(scope, receive, send, 401, "invalid_token", required_scope)
            return
        credentials = scope.get("auth")
        if credentials is None or required_scope not in credentials.scopes:
            await self._invalidate_token(user.access_token)
            await self._reject(scope, receive, send, 401, "invalid_token", required_scope)
            return
        await self._app(scope, _replay(body, receive), send)

    async def _reject(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
        status_code: int,
        error: str,
        required_scope: str,
    ) -> None:
        challenge = (
            f'Bearer resource_metadata="{self._resource_metadata_url}", '
            f'scope="{required_scope}", error="{error}", '
            'error_description="Authorization is required."'
        )
        response = JSONResponse(
            {"error": error, "error_description": "Authorization is required."},
            status_code=status_code,
            headers={"WWW-Authenticate": challenge, "Cache-Control": "no-store"},
        )
        await response(scope, receive, send)


def private_tool_scopes() -> dict[str, str]:
    scopes = {name: "alma:read" for name in ALMA_TOOL_NAMES}
    scopes.update({name: "ilias:read" for name in ILIAS_TOOL_NAMES})
    scopes.update({name: "moodle:read" for name in MOODLE_TOOL_NAMES})
    scopes.update({name: "mail:read" for name in MAIL_TOOL_NAMES})
    scopes.update({name: "ppi:read" for name in PPI_TOOL_NAMES})
    scopes.update(
        {
            "alma_course_discovery": "alma:read",
            "ilias_course_discovery": "ilias:read",
            "moodle_course_discovery": "moodle:read",
        }
    )
    return scopes


def _is_mcp_post(scope: Scope) -> bool:
    return (
        scope["type"] == "http"
        and scope.get("method") == "POST"
        and scope.get("path") == "/mcp"
    )


async def _read_body(receive: Receive) -> bytes:
    chunks: list[bytes] = []
    while True:
        message = await receive()
        if message["type"] == "http.disconnect":
            break
        chunks.append(message.get("body", b""))
        if not message.get("more_body", False):
            break
    return b"".join(chunks)


def _required_scope(body: bytes, tool_scopes: Mapping[str, str]) -> str | None:
    try:
        payload = json.loads(body)
    except (TypeError, ValueError):
        return None
    requests = payload if isinstance(payload, list) else [payload]
    for request in requests:
        if not isinstance(request, dict) or request.get("method") != "tools/call":
            continue
        params = request.get("params")
        if not isinstance(params, dict):
            continue
        name = params.get("name")
        if isinstance(name, str) and name in tool_scopes:
            return tool_scopes[name]
    return None


def _replay(body: bytes, receive: Receive) -> Receive:
    sent = False

    async def replay() -> Message:
        nonlocal sent
        if not sent:
            sent = True
            return {"type": "http.request", "body": body, "more_body": False}
        return await receive()

    return replay
