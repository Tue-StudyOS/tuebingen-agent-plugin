from __future__ import annotations

import pytest

from tuebingen_plugin.auth import require_identity
from tuebingen_plugin.errors import PluginError
from tuebingen_plugin.oauth_provider import AlmaAccessToken


def test_require_identity_accepts_self_hosted_subject() -> None:
    token = AlmaAccessToken(
        token="test-bearer",  # noqa: S106 - synthetic token fixture
        client_id="agent-client",
        scopes=["alma:read"],
        subject="alma:student",
        family_id="family",
    )

    identity = require_identity(token, "alma:read")

    assert identity.subject == "alma:student"
    assert identity.client_id == "agent-client"


def test_require_identity_enforces_scope() -> None:
    token = AlmaAccessToken(
        token="test-bearer",  # noqa: S106 - synthetic token fixture
        client_id="agent-client",
        scopes=["openid"],
        subject="alma:student",
        family_id="family",
    )

    with pytest.raises(PluginError, match="alma:read") as error:
        require_identity(token, "alma:read")
    assert error.value.code == "not_authorized"


def test_require_identity_uses_service_neutral_login_message() -> None:
    with pytest.raises(PluginError) as error:
        require_identity(None, "ilias:read")

    assert error.value.message == "Sign in to use private University services."
