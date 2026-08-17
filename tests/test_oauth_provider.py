from __future__ import annotations

from pathlib import Path
from time import time
from urllib.parse import parse_qs, urlparse

import pytest
from mcp.server.auth.provider import AuthorizationParams, AuthorizeError
from mcp.shared.auth import OAuthClientInformationFull

from tuebingen_plugin.oauth_provider import SelfHostedOAuthProvider
from tuebingen_plugin.oauth_store import EncryptedSQLiteOAuthStore, InMemoryOAuthStore


def _client() -> OAuthClientInformationFull:
    return OAuthClientInformationFull(
        client_id="agent-client",
        redirect_uris=["https://chatgpt.com/connector/oauth/callback"],
        token_endpoint_auth_method="none",  # noqa: S106 - OAuth public client
        grant_types=["authorization_code", "refresh_token"],
        response_types=["code"],
        scope="alma:read",
    )


def _provider() -> SelfHostedOAuthProvider:
    return SelfHostedOAuthProvider(
        issuer_url="https://plugin.example",
        resource_url="https://plugin.example/mcp",
        store=InMemoryOAuthStore(),
        clock=time,
    )


def _params(
    *,
    resource: str = "https://plugin.example/mcp",
    scopes: list[str] | None = None,
) -> AuthorizationParams:
    return AuthorizationParams(
        state="client-state",
        scopes=scopes or ["alma:read"],
        code_challenge="challenge",
        redirect_uri="https://chatgpt.com/connector/oauth/callback",
        redirect_uri_provided_explicitly=True,
        resource=resource,
    )


@pytest.mark.asyncio
async def test_register_and_load_dynamic_client() -> None:
    provider = _provider()

    await provider.register_client(_client())

    loaded = await provider.get_client("agent-client")
    assert loaded is not None
    assert loaded.redirect_uris == _client().redirect_uris
    assert loaded.client_secret is None


@pytest.mark.asyncio
async def test_alma_approval_issues_one_time_code_and_subject_tokens() -> None:
    provider = _provider()
    client = _client()
    await provider.register_client(client)

    login_url = await provider.authorize(client, _params())
    request_id = parse_qs(urlparse(login_url).query)["request"][0]
    pending = await provider.load_pending_authorization(request_id)
    assert pending is not None
    assert pending.client_id == "agent-client"

    callback = await provider.approve_authorization(request_id, subject="alma:student-1")
    callback_query = parse_qs(urlparse(callback).query)
    assert callback_query["state"] == ["client-state"]
    assert callback_query["iss"] == ["https://plugin.example/"]

    code_value = callback_query["code"][0]
    code = await provider.load_authorization_code(client, code_value)
    assert code is not None
    tokens = await provider.exchange_authorization_code(client, code)

    assert await provider.load_authorization_code(client, code_value) is None
    access = await provider.load_access_token(tokens.access_token)
    assert access is not None
    assert access.subject == "alma:student-1"
    assert access.client_id == "agent-client"
    assert access.scopes == ["alma:read"]
    assert access.resource == "https://plugin.example/mcp"
    assert tokens.refresh_token is not None


@pytest.mark.asyncio
async def test_refresh_rotates_token_pair_and_revocation_invalidates_pair() -> None:
    provider = _provider()
    client = _client()
    await provider.register_client(client)
    login_url = await provider.authorize(client, _params())
    request_id = parse_qs(urlparse(login_url).query)["request"][0]
    callback = await provider.approve_authorization(request_id, subject="alma:student-1")
    code_value = parse_qs(urlparse(callback).query)["code"][0]
    code = await provider.load_authorization_code(client, code_value)
    assert code is not None
    initial = await provider.exchange_authorization_code(client, code)
    assert initial.refresh_token is not None

    refresh = await provider.load_refresh_token(client, initial.refresh_token)
    assert refresh is not None
    rotated = await provider.exchange_refresh_token(client, refresh, ["alma:read"])

    assert await provider.load_access_token(initial.access_token) is None
    assert await provider.load_refresh_token(client, initial.refresh_token) is None
    assert rotated.refresh_token is not None
    rotated_refresh = await provider.load_refresh_token(client, rotated.refresh_token)
    assert rotated_refresh is not None
    await provider.revoke_token(rotated_refresh)
    assert await provider.load_access_token(rotated.access_token) is None
    assert await provider.load_refresh_token(client, rotated.refresh_token) is None


@pytest.mark.asyncio
async def test_refresh_token_cannot_be_exchanged_twice() -> None:
    provider = _provider()
    client = _client()
    await provider.register_client(client)
    login_url = await provider.authorize(client, _params())
    request_id = parse_qs(urlparse(login_url).query)["request"][0]
    callback = await provider.approve_authorization(request_id, subject="alma:student-1")
    code_value = parse_qs(urlparse(callback).query)["code"][0]
    code = await provider.load_authorization_code(client, code_value)
    assert code is not None
    initial = await provider.exchange_authorization_code(client, code)
    assert initial.refresh_token is not None
    refresh = await provider.load_refresh_token(client, initial.refresh_token)
    assert refresh is not None

    await provider.exchange_refresh_token(client, refresh, ["alma:read"])

    from mcp.server.auth.provider import TokenError

    with pytest.raises(TokenError, match="already used"):
        await provider.exchange_refresh_token(client, refresh, ["alma:read"])


@pytest.mark.asyncio
async def test_refresh_token_cannot_expand_its_original_scopes() -> None:
    from mcp.server.auth.provider import TokenError

    provider = _provider()
    client = _client()
    login_url = await provider.authorize(client, _params(scopes=["alma:read"]))
    request_id = parse_qs(urlparse(login_url).query)["request"][0]
    callback = await provider.approve_authorization(request_id, subject="student")
    code = await provider.load_authorization_code(
        client, parse_qs(urlparse(callback).query)["code"][0]
    )
    assert code is not None
    initial = await provider.exchange_authorization_code(client, code)
    assert initial.refresh_token is not None
    refresh = await provider.load_refresh_token(client, initial.refresh_token)
    assert refresh is not None

    with pytest.raises(TokenError, match="scope"):
        await provider.exchange_refresh_token(client, refresh, ["alma:read", "mail:read"])

    still_valid = await provider.load_refresh_token(client, initial.refresh_token)
    assert still_valid is not None


@pytest.mark.asyncio
async def test_encrypted_store_restores_oauth_state_without_raw_artifacts(
    tmp_path: Path,
) -> None:
    path = tmp_path / "state.sqlite3"
    key = b"k" * 32
    provider = SelfHostedOAuthProvider(
        issuer_url="https://plugin.example",
        resource_url="https://plugin.example/mcp",
        store=EncryptedSQLiteOAuthStore(path, encryption_key=key),
    )
    client = _client()
    await provider.register_client(client)
    login_url = await provider.authorize(client, _params())
    request_id = parse_qs(urlparse(login_url).query)["request"][0]
    callback = await provider.approve_authorization(request_id, subject="alma:student-1")
    code_value = parse_qs(urlparse(callback).query)["code"][0]

    restarted = SelfHostedOAuthProvider(
        issuer_url="https://plugin.example",
        resource_url="https://plugin.example/mcp",
        store=EncryptedSQLiteOAuthStore(path, encryption_key=key),
    )
    restored_client = await restarted.get_client("agent-client")
    assert restored_client is not None
    code = await restarted.load_authorization_code(restored_client, code_value)
    assert code is not None
    tokens = await restarted.exchange_authorization_code(restored_client, code)
    assert await restarted.load_access_token(tokens.access_token) is not None
    assert code_value.encode() not in path.read_bytes()
    assert tokens.access_token.encode() not in path.read_bytes()


@pytest.mark.asyncio
async def test_authorize_rejects_token_for_another_resource() -> None:
    provider = _provider()
    client = _client()

    with pytest.raises(AuthorizeError) as error:
        await provider.authorize(client, _params(resource="https://attacker.example/mcp"))

    assert error.value.error == "invalid_request"


@pytest.mark.asyncio
async def test_authorize_accepts_independent_learning_service_scopes() -> None:
    provider = _provider()
    client = _client()

    login_url = await provider.authorize(
        client, _params(scopes=["ilias:read", "moodle:read"])
    )
    request_id = parse_qs(urlparse(login_url).query)["request"][0]
    pending = await provider.load_pending_authorization(request_id)

    assert urlparse(login_url).path == "/oauth/university"
    assert pending is not None
    assert pending.scopes == ["ilias:read", "moodle:read"]


@pytest.mark.asyncio
async def test_approval_can_grant_a_consent_subset_of_requested_scopes() -> None:
    provider = _provider()
    client = _client()
    login_url = await provider.authorize(
        client, _params(scopes=["alma:read", "ilias:read", "mail:read"])
    )
    request_id = parse_qs(urlparse(login_url).query)["request"][0]

    callback = await provider.approve_authorization(
        request_id, subject="student", scopes=["alma:read", "ilias:read"]
    )
    code = await provider.load_authorization_code(
        client, parse_qs(urlparse(callback).query)["code"][0]
    )

    assert code is not None
    assert code.scopes == ["alma:read", "ilias:read"]


@pytest.mark.asyncio
async def test_approval_rejects_scope_escalation() -> None:
    provider = _provider()
    client = _client()
    login_url = await provider.authorize(client, _params(scopes=["alma:read"]))
    request_id = parse_qs(urlparse(login_url).query)["request"][0]

    with pytest.raises(AuthorizeError, match="not requested"):
        await provider.approve_authorization(
            request_id, subject="student", scopes=["alma:read", "mail:read"]
        )


@pytest.mark.asyncio
async def test_token_revocation_removes_only_its_scoped_service_sessions() -> None:
    revoked: list[tuple[str, tuple[str, ...]]] = []
    provider = SelfHostedOAuthProvider(
        issuer_url="https://plugin.example",
        resource_url="https://plugin.example/mcp",
        store=InMemoryOAuthStore(),
        on_revoke=lambda subject, scopes: revoked.append((subject, tuple(scopes))),
    )
    client = _client()
    await provider.register_client(client)
    login_url = await provider.authorize(client, _params(scopes=["ilias:read"]))
    request_id = parse_qs(urlparse(login_url).query)["request"][0]
    callback = await provider.approve_authorization(request_id, subject="student")
    code_value = parse_qs(urlparse(callback).query)["code"][0]
    code = await provider.load_authorization_code(client, code_value)
    assert code is not None
    tokens = await provider.exchange_authorization_code(client, code)
    access = await provider.load_access_token(tokens.access_token)
    assert access is not None

    await provider.revoke_token(access)

    assert revoked == [("student", ("ilias:read",))]
