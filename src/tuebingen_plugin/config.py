from __future__ import annotations

from base64 import b64decode
from binascii import Error as Base64Error
from functools import cached_property
from pathlib import Path
from typing import Self

from pydantic import AnyHttpUrl, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Operator configuration. User credentials are deliberately absent."""

    model_config = SettingsConfigDict(env_file=None, extra="ignore")

    public_base_url: AnyHttpUrl
    auth0_issuer: AnyHttpUrl
    auth0_audience: str = Field(min_length=1)
    auth0_jwks_url: AnyHttpUrl | None = None
    allowed_hosts: str = "localhost,127.0.0.1"
    allowed_origins: str = ""
    alma_session_ttl_seconds: int = Field(default=8 * 60 * 60, ge=60, le=24 * 60 * 60)
    alma_session_database_path: Path | None = None
    alma_session_encryption_key: SecretStr | None = None
    connection_intent_ttl_seconds: int = Field(default=10 * 60, ge=60, le=60 * 60)

    @field_validator("public_base_url")
    @classmethod
    def require_https(cls, value: AnyHttpUrl) -> AnyHttpUrl:
        if value.scheme != "https":
            raise ValueError("PUBLIC_BASE_URL must use HTTPS")
        return value

    @model_validator(mode="after")
    def validate_session_persistence(self) -> Self:
        configured = (
            self.alma_session_database_path is not None,
            self.alma_session_encryption_key is not None,
        )
        if configured[0] != configured[1]:
            raise ValueError(
                "ALMA_SESSION_DATABASE_PATH and ALMA_SESSION_ENCRYPTION_KEY "
                "must be configured together"
            )
        if self.alma_session_encryption_key is not None:
            try:
                key = _decode_key(self.alma_session_encryption_key.get_secret_value())
            except (Base64Error, ValueError) as error:
                raise ValueError(
                    "ALMA_SESSION_ENCRYPTION_KEY must be a URL-safe base64 32-byte key"
                ) from error
            if len(key) != 32:
                raise ValueError(
                    "ALMA_SESSION_ENCRYPTION_KEY must be a URL-safe base64 32-byte key"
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
        value = str(self.auth0_issuer)
        return value if value.endswith("/") else f"{value}/"

    @property
    def jwks_url(self) -> str:
        if self.auth0_jwks_url is not None:
            return str(self.auth0_jwks_url)
        return f"{self.issuer}.well-known/jwks.json"

    @property
    def session_encryption_key(self) -> bytes | None:
        if self.alma_session_encryption_key is None:
            return None
        return _decode_key(self.alma_session_encryption_key.get_secret_value())


def _csv(value: str) -> tuple[str, ...]:
    return tuple(item.strip() for item in value.split(",") if item.strip())


def _decode_key(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return b64decode(value + padding, altchars=b"-_", validate=True)
