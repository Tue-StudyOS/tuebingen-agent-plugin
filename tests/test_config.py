from __future__ import annotations

from base64 import urlsafe_b64encode
from pathlib import Path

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


def test_persistent_sessions_require_database_and_32_byte_key() -> None:
    values = {
        "public_base_url": "https://plugin.example/",
        "auth0_issuer": "https://auth.example/",
        "auth0_audience": "https://plugin.example/mcp",
    }

    with pytest.raises(ValidationError, match="configured together"):
        Settings(**values, alma_session_database_path="/data/sessions.sqlite3")
    with pytest.raises(ValidationError, match="32-byte"):
        Settings(
            **values,
            alma_session_database_path="/data/sessions.sqlite3",
            alma_session_encryption_key="too-short",
        )

    settings = Settings(
        **values,
        alma_session_database_path="/data/sessions.sqlite3",
        alma_session_encryption_key=urlsafe_b64encode(b"k" * 32).decode("ascii"),
    )

    assert settings.alma_session_database_path == Path("/data/sessions.sqlite3")
    assert settings.session_encryption_key == b"k" * 32
