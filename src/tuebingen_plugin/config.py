from __future__ import annotations

from base64 import b64decode
from binascii import Error as Base64Error
from functools import cached_property
from pathlib import Path
from typing import Self

from pydantic import (
    AliasChoices,
    AnyHttpUrl,
    Field,
    SecretStr,
    field_validator,
    model_validator,
)
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Operator configuration. User credentials are deliberately absent."""

    model_config = SettingsConfigDict(env_file=None, extra="ignore", populate_by_name=True)

    public_base_url: AnyHttpUrl
    allowed_hosts: str = "localhost,127.0.0.1"
    allowed_origins: str = ""
    openai_apps_challenge: str | None = Field(default=None, min_length=1, max_length=2048)
    alma_session_ttl_seconds: int = Field(default=8 * 60 * 60, ge=60, le=24 * 60 * 60)
    state_database_path: Path | None = Field(
        default=None,
        validation_alias=AliasChoices(
            "SERVICE_STATE_DATABASE_PATH", "ALMA_SESSION_DATABASE_PATH"
        ),
    )
    state_encryption_key: SecretStr | None = Field(
        default=None,
        validation_alias=AliasChoices(
            "SERVICE_STATE_ENCRYPTION_KEY", "ALMA_SESSION_ENCRYPTION_KEY"
        ),
    )
    connection_intent_ttl_seconds: int = Field(default=10 * 60, ge=60, le=60 * 60)

    @field_validator("public_base_url")
    @classmethod
    def require_https(cls, value: AnyHttpUrl) -> AnyHttpUrl:
        if value.scheme != "https":
            raise ValueError("PUBLIC_BASE_URL must use HTTPS")
        return value

    @field_validator("openai_apps_challenge", mode="before")
    @classmethod
    def validate_openai_apps_challenge(cls, value: object) -> object:
        if value is None or value == "":
            return None
        if not isinstance(value, str):
            return value
        if value != value.strip() or not value.isprintable():
            raise ValueError(
                "OPENAI_APPS_CHALLENGE must contain printable characters without "
                "leading or trailing whitespace"
            )
        return value

    @model_validator(mode="after")
    def validate_session_persistence(self) -> Self:
        configured = (
            self.state_database_path is not None,
            self.state_encryption_key is not None,
        )
        if configured[0] != configured[1]:
            raise ValueError(
                "SERVICE_STATE_DATABASE_PATH and SERVICE_STATE_ENCRYPTION_KEY "
                "must be configured together"
            )
        if self.state_encryption_key is not None:
            try:
                key = _decode_key(self.state_encryption_key.get_secret_value())
            except (Base64Error, ValueError) as error:
                raise ValueError(
                    "SERVICE_STATE_ENCRYPTION_KEY must be a URL-safe base64 32-byte key"
                ) from error
            if len(key) != 32:
                raise ValueError(
                    "SERVICE_STATE_ENCRYPTION_KEY must be a URL-safe base64 32-byte key"
                )
        return self

    @cached_property
    def hosts(self) -> tuple[str, ...]:
        return _csv(self.allowed_hosts)

    @cached_property
    def origins(self) -> tuple[str, ...]:
        return _csv(self.allowed_origins)

    @property
    def issuer(self) -> str:
        return str(self.public_base_url)

    @property
    def resource_url(self) -> str:
        return f"{str(self.public_base_url).rstrip('/')}/mcp"

    @property
    def state_key(self) -> bytes | None:
        if self.state_encryption_key is None:
            return None
        return _decode_key(self.state_encryption_key.get_secret_value())


def _csv(value: str) -> tuple[str, ...]:
    return tuple(item.strip() for item in value.split(",") if item.strip())


def _decode_key(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return b64decode(value + padding, altchars=b"-_", validate=True)
