from __future__ import annotations

from tuebingen_plugin.errors import PluginError


def safe_ppi_catalog(value: object) -> dict[str, object]:
    return {
        "tokens": _integer(_get(value, "tokens")),
        "lectures": [_catalog_lecture(item) for item in _lectures(value)],
    }


def safe_ppi_borrowed(value: object) -> dict[str, object]:
    return {
        "tokens": _integer(_get(value, "tokens")),
        "lectures": [_borrowed_lecture(item) for item in _lectures(value)],
    }


def _catalog_lecture(value: object) -> dict[str, object]:
    return {
        "id": _optional_integer(_get(value, "id")),
        "title": _text(_get(value, "title"), 500),
        "protocol_count": _integer(_get(value, "protocol_count")),
        "borrowed": bool(_get(value, "borrowed")),
    }


def _borrowed_lecture(value: object) -> dict[str, object]:
    return {
        "id": _optional_integer(_get(value, "id")),
        "title": _text(_get(value, "title"), 500),
        "borrowed_until": _text(_get(value, "borrowed_until"), 100),
        "download_available": bool(_get(value, "download_available")),
    }


def _lectures(value: object) -> list[object] | tuple[object, ...]:
    lectures = _get(value, "lectures")
    if not isinstance(lectures, (list, tuple)):
        raise PluginError("upstream_unavailable", "PPI returned an invalid response.")
    return lectures[:100]


def _get(value: object, key: str) -> object:
    if isinstance(value, dict):
        return value.get(key)
    return getattr(value, key, None)


def _text(value: object, limit: int) -> str:
    return value[:limit] if isinstance(value, str) else ""


def _integer(value: object) -> int:
    return value if isinstance(value, int) else 0


def _optional_integer(value: object) -> int | None:
    return value if isinstance(value, int) else None
