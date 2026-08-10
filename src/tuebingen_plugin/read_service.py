from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import anyio
from mcp.server.auth.provider import AccessToken
from mcp.types import CallToolResult, TextContent, ToolAnnotations
from pydantic import AnyHttpUrl
from tue_api_wrapper.config import AlmaLoginError  # type: ignore[import-untyped]

from tuebingen_plugin.auth import require_identity
from tuebingen_plugin.errors import PluginError
from tuebingen_plugin.oauth_challenge import build_oauth_challenge, oauth_error_meta
from tuebingen_plugin.output_safety import safe_connected_data
from tuebingen_plugin.serialization import response_envelope
from tuebingen_plugin.sessions import AlmaSessionRegistry
from tuebingen_plugin.ui import WIDGET_URI

TokenProvider = Callable[[], AccessToken | None]
ClientOperation = Callable[[object], object]

READ_ONLY = ToolAnnotations(
    read_only_hint=True,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=False,
)


def tool_meta(scope: str) -> dict[str, object]:
    return {
        "securitySchemes": [{"type": "oauth2", "scopes": [scope]}],
        "ui": {"resourceUri": WIDGET_URI},
        "openai/outputTemplate": WIDGET_URI,
    }


class ConnectedReadService:
    def __init__(
        self,
        *,
        name: str,
        scope: str,
        sessions: AlmaSessionRegistry,
        token_provider: TokenProvider,
        public_base_url: AnyHttpUrl,
        session_error_types: tuple[type[Exception], ...] = (AlmaLoginError,),
    ) -> None:
        self._name = name
        self._scope = scope
        self._sessions = sessions
        self._token_provider = token_provider
        self._challenge = build_oauth_challenge(public_base_url, scope)
        self._session_error_types = session_error_types

    async def call(self, operation: ClientOperation) -> CallToolResult:
        try:
            data = await self.run(operation)
            return _success(response_envelope(self._name, safe_connected_data(data)))
        except PluginError as error:
            return self.failure(error)

    async def run(self, operation: ClientOperation) -> object:
        subject: str | None = None
        try:
            identity = require_identity(self._token_provider(), self._scope)
            subject = identity.subject
            client = self._sessions.get(subject)
            data = await anyio.to_thread.run_sync(operation, client)
            self._sessions.refresh(subject)
            return data
        except self._session_error_types as error:
            if subject is not None:
                self._sessions.disconnect(subject)
            raise PluginError(
                "session_expired",
                f"The {self._name} session expired; connect it again.",
            ) from error
        except PluginError:
            raise
        except Exception as error:
            raise PluginError(
                "upstream_unavailable",
                f"{self._name.title()} is temporarily unavailable.",
            ) from error

    def failure(self, error: PluginError) -> CallToolResult:
        payload = error.as_dict()
        return CallToolResult(
            content=[TextContent(type="text", text=json.dumps(payload))],
            structured_content=payload,
            is_error=True,
            _meta=oauth_error_meta(error, oauth_challenge=self._challenge),
        )


def _success(payload: dict[str, Any]) -> CallToolResult:
    return CallToolResult(
        content=[TextContent(type="text", text=json.dumps(payload, ensure_ascii=False))],
        structured_content=payload,
    )
