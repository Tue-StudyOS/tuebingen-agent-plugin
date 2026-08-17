from __future__ import annotations

from secrets import token_urlsafe
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse

from pydantic import BaseModel


def opaque_token() -> str:
    return token_urlsafe(32)


def without_secret(model: BaseModel, field: str) -> dict[str, object]:
    return model.model_dump(mode="json", exclude={field})


def append_query(url: str, **params: str | None) -> str:
    parsed = urlparse(url)
    query = [
        (key, value) for key, values in parse_qs(parsed.query).items() for value in values
    ]
    query.extend((key, value) for key, value in params.items() if value is not None)
    return urlunparse(parsed._replace(query=urlencode(query)))
