from __future__ import annotations

from collections.abc import Callable
from time import time

from mcp.server.auth.provider import (
    AccessToken,
    AuthorizationCode,
    AuthorizationParams,
    AuthorizeError,
    IdentityAssertionParams,
    RefreshToken,
    TokenError,
)
from mcp.shared.auth import OAuthClientInformationFull, OAuthToken
from pydantic import AnyUrl, BaseModel

from tuebingen_plugin.oauth_store import OAuthStore
from tuebingen_plugin.oauth_utils import append_query, opaque_token, without_secret

DEFAULT_SCOPE = "alma:read"
SUPPORTED_SCOPES = (
    DEFAULT_SCOPE,
    "ilias:read",
    "moodle:read",
    "mail:read",
    "ppi:read",
)
RevocationHandler = Callable[[str, list[str]], None]


class PendingAuthorization(BaseModel):
    client_id: str
    state: str | None
    scopes: list[str]
    code_challenge: str
    redirect_uri: AnyUrl
    redirect_uri_provided_explicitly: bool
    resource: str


class AlmaAuthorizationCode(AuthorizationCode):
    subject: str


class AlmaAccessToken(AccessToken):
    subject: str
    family_id: str


class AlmaRefreshToken(RefreshToken):
    subject: str
    resource: str
    family_id: str


class SelfHostedOAuthProvider:
    """Opaque OAuth 2.1 artifacts backed by the project-owned secure store."""

    def __init__(
        self,
        *,
        issuer_url: str,
        resource_url: str,
        store: OAuthStore,
        clock: Callable[[], float] = time,
        pending_ttl_seconds: int = 10 * 60,
        code_ttl_seconds: int = 5 * 60,
        access_ttl_seconds: int = 60 * 60,
        refresh_ttl_seconds: int = 30 * 24 * 60 * 60,
        on_revoke: RevocationHandler | None = None,
    ) -> None:
        self._issuer = f"{issuer_url.rstrip('/')}/"
        self._resource = resource_url.rstrip("/")
        self._store = store
        self._clock = clock
        self._pending_ttl = pending_ttl_seconds
        self._code_ttl = code_ttl_seconds
        self._access_ttl = access_ttl_seconds
        self._refresh_ttl = refresh_ttl_seconds
        self._on_revoke = on_revoke

    async def get_client(self, client_id: str) -> OAuthClientInformationFull | None:
        record = self._store.get("client", client_id)
        if record is None:
            return None
        return OAuthClientInformationFull.model_validate(record.payload)

    async def register_client(self, client_info: OAuthClientInformationFull) -> None:
        if not client_info.client_id:
            raise ValueError("registered OAuth clients require a client_id")
        self._store.put(
            "client", client_info.client_id, client_info.model_dump(mode="json")
        )

    async def authorize(
        self, client: OAuthClientInformationFull, params: AuthorizationParams
    ) -> str:
        if not client.client_id:
            raise AuthorizeError("invalid_request", "OAuth client is missing an ID")
        resource = (params.resource or self._resource).rstrip("/")
        if resource != self._resource:
            raise AuthorizeError("invalid_request", "Unsupported resource indicator")
        scopes = params.scopes or [DEFAULT_SCOPE]
        if any(scope not in SUPPORTED_SCOPES for scope in scopes):
            raise AuthorizeError("invalid_scope", "Unsupported university service scope")
        request_id = opaque_token()
        pending = PendingAuthorization(
            client_id=client.client_id,
            state=params.state,
            scopes=scopes,
            code_challenge=params.code_challenge,
            redirect_uri=params.redirect_uri,
            redirect_uri_provided_explicitly=params.redirect_uri_provided_explicitly,
            resource=self._resource,
        )
        self._store.put(
            "pending",
            request_id,
            pending.model_dump(mode="json"),
            expires_at=self._clock() + self._pending_ttl,
        )
        return append_query(f"{self._issuer}oauth/university", request=request_id)

    async def load_pending_authorization(
        self, request_id: str
    ) -> PendingAuthorization | None:
        record = self._store.get("pending", request_id)
        return (
            PendingAuthorization.model_validate(record.payload)
            if record is not None
            else None
        )

    async def approve_authorization(
        self,
        request_id: str,
        *,
        subject: str,
        scopes: list[str] | None = None,
    ) -> str:
        pending = await self.load_pending_authorization(request_id)
        if pending is None:
            raise AuthorizeError("invalid_request", "Authorization request expired")
        granted_scopes = scopes if scopes is not None else pending.scopes
        if not granted_scopes:
            raise AuthorizeError("invalid_scope", "Choose at least one service")
        if any(scope not in pending.scopes for scope in granted_scopes):
            raise AuthorizeError("invalid_scope", "A granted scope was not requested")
        if not self._store.delete("pending", request_id):
            raise AuthorizeError("invalid_request", "Authorization request expired")
        code_value = opaque_token()
        code = AlmaAuthorizationCode(
            code=code_value,
            scopes=granted_scopes,
            expires_at=self._clock() + self._code_ttl,
            client_id=pending.client_id,
            code_challenge=pending.code_challenge,
            redirect_uri=pending.redirect_uri,
            redirect_uri_provided_explicitly=pending.redirect_uri_provided_explicitly,
            resource=pending.resource,
            subject=subject,
        )
        self._store.put(
            "code",
            code_value,
            without_secret(code, "code"),
            expires_at=code.expires_at,
        )
        return append_query(
            str(pending.redirect_uri),
            code=code_value,
            state=pending.state,
            iss=self._issuer,
        )

    async def load_authorization_code(
        self, client: OAuthClientInformationFull, authorization_code: str
    ) -> AlmaAuthorizationCode | None:
        record = self._store.get("code", authorization_code)
        if record is None:
            return None
        code = AlmaAuthorizationCode.model_validate(
            {**record.payload, "code": authorization_code}
        )
        return code if code.client_id == client.client_id else None

    async def exchange_authorization_code(
        self, client: OAuthClientInformationFull, authorization_code: AuthorizationCode
    ) -> OAuthToken:
        alma_code = AlmaAuthorizationCode.model_validate(authorization_code.model_dump())
        if client.client_id != alma_code.client_id or not self._store.delete(
            "code", alma_code.code
        ):
            raise TokenError("invalid_grant", "Authorization code was already used")
        return self._issue_pair(
            client_id=alma_code.client_id,
            subject=alma_code.subject,
            scopes=alma_code.scopes,
            resource=alma_code.resource or self._resource,
        )

    async def load_refresh_token(
        self, client: OAuthClientInformationFull, refresh_token: str
    ) -> AlmaRefreshToken | None:
        record = self._store.get("refresh", refresh_token)
        if record is None:
            return None
        loaded = AlmaRefreshToken.model_validate({**record.payload, "token": refresh_token})
        return loaded if loaded.client_id == client.client_id else None

    async def exchange_refresh_token(
        self,
        client: OAuthClientInformationFull,
        refresh_token: RefreshToken,
        scopes: list[str],
    ) -> OAuthToken:
        alma_refresh = AlmaRefreshToken.model_validate(refresh_token.model_dump())
        if client.client_id != alma_refresh.client_id:
            raise TokenError("invalid_grant", "Refresh token client mismatch")
        granted_scopes = scopes or alma_refresh.scopes
        if any(scope not in alma_refresh.scopes for scope in granted_scopes):
            raise TokenError("invalid_scope", "Refresh token cannot expand its scopes")
        if self._store.delete_family(alma_refresh.family_id) == 0:
            raise TokenError("invalid_grant", "Refresh token was already used")
        return self._issue_pair(
            client_id=alma_refresh.client_id,
            subject=alma_refresh.subject,
            scopes=granted_scopes,
            resource=alma_refresh.resource,
        )

    async def load_access_token(self, token: str) -> AlmaAccessToken | None:
        record = self._store.get("access", token)
        if record is None:
            return None
        return AlmaAccessToken.model_validate({**record.payload, "token": token})

    async def revoke_token(self, token: AccessToken | RefreshToken) -> None:
        family_id = getattr(token, "family_id", None)
        removed = self._store.delete_family(family_id) if isinstance(family_id, str) else 0
        subject = getattr(token, "subject", None)
        if removed and isinstance(subject, str) and self._on_revoke is not None:
            self._on_revoke(subject, list(token.scopes))

    async def exchange_identity_assertion(
        self,
        client: OAuthClientInformationFull,
        params: IdentityAssertionParams,
    ) -> OAuthToken:
        del client, params
        raise TokenError("unsupported_grant_type", "Identity assertions are not supported")

    def _issue_pair(
        self, *, client_id: str, subject: str, scopes: list[str], resource: str
    ) -> OAuthToken:
        now = int(self._clock())
        family = opaque_token()
        access_value = opaque_token()
        refresh_value = opaque_token()
        access = AlmaAccessToken(
            token=access_value,
            client_id=client_id,
            scopes=scopes,
            expires_at=now + self._access_ttl,
            resource=resource,
            subject=subject,
            family_id=family,
        )
        refresh = AlmaRefreshToken(
            token=refresh_value,
            client_id=client_id,
            scopes=scopes,
            expires_at=now + self._refresh_ttl,
            subject=subject,
            resource=resource,
            family_id=family,
        )
        self._store.put(
            "access",
            access_value,
            without_secret(access, "token"),
            expires_at=access.expires_at,
            family=family,
        )
        self._store.put(
            "refresh",
            refresh_value,
            without_secret(refresh, "token"),
            expires_at=refresh.expires_at,
            family=family,
        )
        return OAuthToken(
            access_token=access_value,
            expires_in=self._access_ttl,
            scope=" ".join(scopes),
            refresh_token=refresh_value,
        )
