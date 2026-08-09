from __future__ import annotations

from functools import cached_property

from pydantic import AnyHttpUrl, Field, field_validator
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
    connection_intent_ttl_seconds: int = Field(default=10 * 60, ge=60, le=60 * 60)

    @field_validator("public_base_url")
    @classmethod
    def require_https(cls, value: AnyHttpUrl) -> AnyHttpUrl:
        if value.scheme != "https":
            raise ValueError("PUBLIC_BASE_URL must use HTTPS")
        return value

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


def _csv(value: str) -> tuple[str, ...]:
    return tuple(item.strip() for item in value.split(",") if item.strip())
