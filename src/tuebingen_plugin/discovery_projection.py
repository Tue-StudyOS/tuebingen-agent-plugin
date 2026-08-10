from __future__ import annotations

from urllib.parse import urlsplit

from tuebingen_plugin.errors import PluginError
from tuebingen_plugin.serialization import serialize

_ORIGINS = {
    "alma": "alma.uni-tuebingen.de",
    "ilias": "ovidius.uni-tuebingen.de",
    "moodle": "moodle.zdv.uni-tuebingen.de",
}


def safe_discovery_result(value: object) -> dict[str, object]:
    payload = serialize(value)
    if not isinstance(payload, dict) or not isinstance(payload.get("document"), dict):
        raise PluginError(
            "upstream_unavailable", "Course discovery returned an invalid result."
        )
    document = payload["document"]
    source = _string(document.get("source"), 32)
    return {
        "source": source,
        "kind": _string(document.get("kind"), 80),
        "title": _string(document.get("title"), 500),
        "url": _safe_url(source, document.get("url")),
        "module_code": _optional_string(document.get("module_code"), 120),
        "term": _optional_string(document.get("term"), 120),
        "instructors": _strings(document.get("instructors"), limit=20),
        "tags": _strings(document.get("tags"), limit=30),
        "score": _number(payload.get("score")),
        "match_reason": _string(payload.get("match_reason"), 500),
    }


def _safe_url(source: str, value: object) -> str | None:
    if not isinstance(value, str) or not value:
        return None
    parsed = urlsplit(value)
    if (
        parsed.scheme != "https"
        or parsed.hostname != _ORIGINS.get(source)
        or parsed.port not in {None, 443}
        or parsed.username is not None
        or parsed.password is not None
    ):
        return None
    return value[:2048]


def _string(value: object, limit: int) -> str:
    return value[:limit] if isinstance(value, str) else ""


def _optional_string(value: object, limit: int) -> str | None:
    text = _string(value, limit)
    return text or None


def _strings(value: object, *, limit: int) -> list[str]:
    if not isinstance(value, list):
        return []
    return [_string(item, 200) for item in value[:limit] if isinstance(item, str)]


def _number(value: object) -> float:
    return float(value) if isinstance(value, (int, float)) else 0.0
