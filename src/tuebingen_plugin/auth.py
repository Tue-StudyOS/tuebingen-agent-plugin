from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, cast

import anyio
import jwt
from jwt import PyJWKClient
from mcp.server.auth.provider import AccessToken

from tuebingen_plugin.config import Settings
from tuebingen_plugin.errors import PluginError

KeyResolver = Callable[[str], object]


@dataclass(frozen=True)
class Identity:
    subject: str
    client_id: str


class Auth0TokenVerifier:
    """Verify Auth0 RS256 access tokens without persisting bearer values."""

    def __init__(self, settings: Settings, key_resolver: KeyResolver | None = None) -> None:
        self._settings = settings
        self._jwk_client = PyJWKClient(settings.jwks_url)
        self._key_resolver = key_resolver or self._resolve_key

    def _resolve_key(self, token: str) -> object:
        return self._jwk_client.get_signing_key_from_jwt(token).key

    async def verify_token(self, token: str) -> AccessToken | None:
        try:
            key = await anyio.to_thread.run_sync(self._key_resolver, token)
            claims = jwt.decode(
                token,
                cast(Any, key),
                algorithms=["RS256"],
                audience=self._settings.auth0_audience,
                issuer=self._settings.issuer,
                options={"require": ["exp", "iat", "iss", "aud", "sub"]},
            )
            subject = _non_empty(claims.get("sub"))
            client_id = _non_empty(claims.get("azp") or claims.get("client_id"))
            if subject is None or client_id is None:
                return None
            scopes = _scopes(claims)
            return AccessToken(
                token=token,
                client_id=client_id,
                scopes=scopes,
                expires_at=int(claims["exp"]),
                resource=self._settings.auth0_audience,
                subject=subject,
                claims={"iss": self._settings.issuer},
            )
        except (jwt.PyJWTError, OSError, ValueError, TypeError):
            return None


def require_identity(token: AccessToken | None, required_scope: str) -> Identity:
    if token is None or not token.subject:
        raise PluginError("not_authorized", "Sign in to use private Alma tools.")
    if required_scope not in token.scopes:
        raise PluginError(
            "not_authorized",
            f"The OAuth token is missing the required {required_scope} scope.",
        )
    return Identity(subject=token.subject, client_id=token.client_id)


def _non_empty(value: object) -> str | None:
    return value if isinstance(value, str) and value else None


def _scopes(claims: dict[str, Any]) -> list[str]:
    scope = claims.get("scope")
    if isinstance(scope, str):
        return [item for item in scope.split() if item]
    permissions = claims.get("permissions")
    if isinstance(permissions, list):
        return [item for item in permissions if isinstance(item, str) and item]
    return []
