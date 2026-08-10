from __future__ import annotations

from tuebingen_plugin.errors import PluginError


def safe_mailboxes(value: object) -> list[dict[str, object]]:
    if not isinstance(value, (list, tuple)):
        raise _invalid()
    return [_mailbox(item) for item in value]


def safe_mailbox(value: object) -> dict[str, object]:
    messages = _get(value, "messages")
    if not isinstance(messages, (list, tuple)):
        raise _invalid()
    return {
        "mailbox": _text(_get(value, "mailbox"), 512),
        "unread_count": _integer(_get(value, "unread_count")),
        "messages": [_message_summary(item) for item in messages[:50]],
    }


def safe_mail_message(value: object) -> dict[str, object]:
    return {
        **_message_summary(value),
        "mailbox": _text(_get(value, "mailbox"), 512),
        "to_recipients": _texts(_get(value, "to_recipients"), 50, 320),
        "cc_recipients": _texts(_get(value, "cc_recipients"), 50, 320),
        "body_text": _optional_text(_get(value, "body_text"), 20_000),
        "attachment_names": _texts(_get(value, "attachment_names"), 50, 255),
    }


def _mailbox(value: object) -> dict[str, object]:
    return {
        "name": _text(_get(value, "name"), 512),
        "label": _text(_get(value, "label"), 512),
        "special_use": _optional_text(_get(value, "special_use"), 80),
        "message_count": _optional_integer(_get(value, "message_count")),
        "unread_count": _optional_integer(_get(value, "unread_count")),
    }


def _message_summary(value: object) -> dict[str, object]:
    return {
        "uid": _text(_get(value, "uid"), 128),
        "subject": _text(_get(value, "subject"), 1000),
        "from_name": _optional_text(_get(value, "from_name"), 320),
        "from_address": _optional_text(_get(value, "from_address"), 320),
        "received_at": _optional_text(_get(value, "received_at"), 100),
        "preview": _optional_text(_get(value, "preview"), 1000),
        "is_unread": bool(_get(value, "is_unread")),
        "is_approved_broadcast": bool(_get(value, "is_approved_broadcast")),
    }


def _get(value: object, key: str) -> object:
    if isinstance(value, dict):
        return value.get(key)
    return getattr(value, key, None)


def _texts(value: object, count: int, length: int) -> list[str]:
    if not isinstance(value, (list, tuple)):
        return []
    return [_text(item, length) for item in value[:count] if isinstance(item, str)]


def _text(value: object, limit: int) -> str:
    return value[:limit] if isinstance(value, str) else ""


def _optional_text(value: object, limit: int) -> str | None:
    text = _text(value, limit)
    return text or None


def _integer(value: object) -> int:
    return value if isinstance(value, int) else 0


def _optional_integer(value: object) -> int | None:
    return value if isinstance(value, int) else None


def _invalid() -> PluginError:
    return PluginError("upstream_unavailable", "Mail returned an invalid response.")
