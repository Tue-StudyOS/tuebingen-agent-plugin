from __future__ import annotations

from tuebingen_plugin.errors import PluginError
from tuebingen_plugin.serialization import serialize

_SAFE_MOODLE_COURSE_FIELDS = (
    "id",
    "title",
    "source_url",
    "course_url",
    "summary",
    "teachers",
    "self_enrolment_available",
    "requires_enrolment_key",
    "enrolment_label",
)

_PRIVATE_RESPONSE_FIELDS = {
    "action_url",
    "cookie",
    "cookies",
    "csrf_token",
    "enrolment_key_field_name",
    "password",
    "payload",
    "sesskey",
    "token",
}


def safe_connected_data(value: object) -> object:
    """Preserve read data while removing credentials and mutation affordances."""
    return _without_private_fields(serialize(value))


def safe_moodle_course(value: object) -> dict[str, object]:
    payload = serialize(value)
    if not isinstance(payload, dict):
        raise PluginError(
            "upstream_unavailable", "Moodle returned an invalid course response."
        )
    return {key: payload[key] for key in _SAFE_MOODLE_COURSE_FIELDS if key in payload}


def _without_private_fields(value: object) -> object:
    if isinstance(value, dict):
        return {
            key: _without_private_fields(item)
            for key, item in value.items()
            if not _is_private_field(key)
        }
    if isinstance(value, list):
        return [_without_private_fields(item) for item in value]
    return value


def _is_private_field(key: object) -> bool:
    if not isinstance(key, str):
        return False
    normalized = key.casefold()
    return normalized in _PRIVATE_RESPONSE_FIELDS or normalized.endswith("_action_url")
