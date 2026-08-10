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
        )


def test_settings_normalize_security_lists() -> None:
    settings = Settings(
        public_base_url="https://plugin.example/",
        allowed_hosts="plugin.example, localhost",
        allowed_origins="https://plugin.example,https://chatgpt.com",
    )

    assert str(settings.public_base_url) == "https://plugin.example/"
    assert settings.hosts == ("plugin.example", "localhost")
    assert settings.origins == ("https://plugin.example", "https://chatgpt.com")
    assert settings.alma_session_ttl_seconds == 8 * 60 * 60


def test_domain_challenge_rejects_whitespace_and_control_characters() -> None:
    for challenge in (" leading", "trailing ", "line\nbreak"):
        with pytest.raises(ValidationError, match="OPENAI_APPS_CHALLENGE"):
            Settings(
                public_base_url="https://plugin.example/",
                openai_apps_challenge=challenge,
            )


def test_persistent_sessions_require_database_and_32_byte_key() -> None:
    values = {
        "public_base_url": "https://plugin.example/",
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
        state_database_path="/data/sessions.sqlite3",
        state_encryption_key=urlsafe_b64encode(b"k" * 32).decode("ascii"),
    )

    assert settings.state_database_path == Path("/data/sessions.sqlite3")
    assert settings.state_key == b"k" * 32
