from __future__ import annotations

from collections.abc import Callable
from typing import Any

from requests import Response, Session

from tuebingen_plugin.url_safety import require_same_origin_redirect


def with_same_origin_redirects(
    factory: Callable[[], object], *, origin: str
) -> Callable[[], object]:
    def create() -> object:
        client = factory()
        add_same_origin_redirect_guard(client, origin=origin)
        return client

    return create


def add_same_origin_redirect_guard(client: object, *, origin: str) -> None:
    session = getattr(client, "session", None)
    if isinstance(session, Session):
        session.hooks.setdefault("response", []).append(_guard(origin))


def _guard(origin: str) -> Callable[..., None]:
    def reject_cross_origin(response: Response, *args: Any, **kwargs: Any) -> None:
        if response.is_redirect or response.is_permanent_redirect:
            location = response.headers.get("Location")
            if location:
                require_same_origin_redirect(response.url, location, origin)

    return reject_cross_origin
