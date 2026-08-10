from __future__ import annotations

from pydantic import AnyHttpUrl

from tuebingen_plugin.errors import PluginError


def build_oauth_challenge(public_base_url: AnyHttpUrl, scope: str) -> str:
    origin = str(public_base_url).rstrip("/")
    return (
        f'Bearer resource_metadata="{origin}/.well-known/'
        f'oauth-protected-resource/mcp", scope="{scope}"'
    )


def oauth_error_meta(
    error: PluginError, *, oauth_challenge: str
) -> dict[str, list[str]] | None:
    oauth_error = error.details.get("oauth_error")
    if error.code in {"connection_required", "session_expired"}:
        oauth_error = "invalid_token"
    if error.code not in {
        "not_authorized",
        "connection_required",
        "session_expired",
    } or not isinstance(oauth_error, str):
        return None

    challenge = (
        f'{oauth_challenge}, error="{oauth_error}", '
        'error_description="Authorization is required."'
    )
    return {"mcp/www_authenticate": [challenge]}
