from __future__ import annotations

from dataclasses import dataclass

from mcp.server.auth.provider import AccessToken

from tuebingen_plugin.errors import PluginError


@dataclass(frozen=True)
class Identity:
    subject: str
    client_id: str


def require_identity(token: AccessToken | None, required_scope: str) -> Identity:
    if token is None or not token.subject:
        raise PluginError(
            "not_authorized",
            "Sign in to use private University services.",
            {"oauth_error": "invalid_token"},
        )
    if required_scope not in token.scopes:
        raise PluginError(
            "not_authorized",
            f"The OAuth token is missing the required {required_scope} scope.",
            {"oauth_error": "insufficient_scope"},
        )
    return Identity(subject=token.subject, client_id=token.client_id)
