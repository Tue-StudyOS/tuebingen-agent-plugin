from __future__ import annotations

from time import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from tuebingen_plugin.auth import Auth0TokenVerifier, require_identity
from tuebingen_plugin.config import Settings
from tuebingen_plugin.errors import PluginError

PRIVATE_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


def _settings() -> Settings:
    return Settings(
        public_base_url="https://plugin.example",
        auth0_issuer="https://auth.example/",
        auth0_audience="https://plugin.example/mcp",
    )


def _token(**overrides: object) -> str:
    claims: dict[str, object] = {
        "iss": "https://auth.example/",
        "aud": "https://plugin.example/mcp",
        "sub": "auth0|student",
        "azp": "agent-client",
        "scope": "openid alma:read",
        "iat": int(time()) - 1,
        "exp": int(time()) + 300,
    }
    claims.update(overrides)
    return jwt.encode(claims, PRIVATE_KEY, algorithm="RS256")


@pytest.mark.asyncio
async def test_verifier_accepts_expected_auth0_access_token() -> None:
    verifier = Auth0TokenVerifier(
        _settings(), key_resolver=lambda _: PRIVATE_KEY.public_key()
    )

    access_token = await verifier.verify_token(_token())

    assert access_token is not None
    assert access_token.subject == "auth0|student"
    assert access_token.client_id == "agent-client"
    assert access_token.scopes == ["openid", "alma:read"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "overrides",
    [
        {"iss": "https://attacker.example/"},
        {"aud": "https://other.example/mcp"},
        {"exp": int(time()) - 1},
        {"sub": ""},
        {"azp": ""},
    ],
)
async def test_verifier_rejects_invalid_identity_claims(
    overrides: dict[str, object],
) -> None:
    verifier = Auth0TokenVerifier(
        _settings(), key_resolver=lambda _: PRIVATE_KEY.public_key()
    )

    assert await verifier.verify_token(_token(**overrides)) is None


def test_require_identity_enforces_scope() -> None:
    from mcp.server.auth.provider import AccessToken

    token = AccessToken(
        token="test-bearer",  # noqa: S106 - synthetic token fixture
        client_id="agent-client",
        scopes=["openid"],
        subject="auth0|student",
    )

    with pytest.raises(PluginError, match="alma:read") as error:
        require_identity(token, "alma:read")
    assert error.value.code == "not_authorized"
