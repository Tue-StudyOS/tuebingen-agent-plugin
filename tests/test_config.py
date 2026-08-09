from __future__ import annotations

import pytest
from pydantic import ValidationError

from tuebingen_plugin.config import Settings


def test_settings_require_https_public_url() -> None:
    with pytest.raises(ValidationError):
        Settings(
            public_base_url="http://plugin.example",
            auth0_issuer="https://auth.example/",
            auth0_audience="https://plugin.example/mcp",
        )


def test_settings_normalize_security_lists() -> None:
    settings = Settings(
        public_base_url="https://plugin.example/",
        auth0_issuer="https://auth.example/",
        auth0_audience="https://plugin.example/mcp",
        allowed_hosts="plugin.example, localhost",
        allowed_origins="https://plugin.example,https://chatgpt.com",
    )

    assert str(settings.public_base_url) == "https://plugin.example/"
    assert settings.hosts == ("plugin.example", "localhost")
    assert settings.origins == ("https://plugin.example", "https://chatgpt.com")
    assert settings.alma_session_ttl_seconds == 8 * 60 * 60

