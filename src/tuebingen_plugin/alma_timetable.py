from __future__ import annotations

import re
from typing import Protocol

from tue_api_wrapper.alma_timetable_html import (  # type: ignore[import-untyped]
    parse_timetable_contract,
)

from tuebingen_plugin.errors import PluginError


class TimetableClient(Protocol):
    timetable_url: str

    def fetch_timetable_page(self) -> str: ...

    def fetch_timetable_for_term(self, term_label: str) -> object: ...


def fetch_timetable(client: TimetableClient, term_label: str | None) -> object:
    page = client.fetch_timetable_page()
    contract = parse_timetable_contract(page, client.timetable_url)
    resolved_term = _resolve_term(contract, term_label)
    return client.fetch_timetable_for_term(resolved_term)


def _resolve_term(contract: object, requested: str | None) -> str:
    terms = tuple(getattr(contract, "terms", ()))
    selected = getattr(contract, "selected_term_label", None)
    raw = requested.strip() if requested and requested.strip() else selected

    if not terms:
        if raw:
            return str(raw)
        raise PluginError(
            "upstream_unavailable",
            "Alma did not expose a selected timetable term.",
        )

    if raw:
        key = _term_key(str(raw))
        for option in terms:
            if key in {_term_key(str(option.label)), str(option.value).casefold()}:
                return str(option.label)

    raise PluginError(
        "invalid_request",
        "The requested Alma timetable term is not available.",
        {"available_terms": [str(option.label) for option in terms]},
    )


def _term_key(value: str) -> str:
    normalized = value.strip().casefold()
    normalized = re.sub(r"\bsommersemester\b", "sommer", normalized)
    normalized = re.sub(r"\bwintersemester\b", "winter", normalized)
    return " ".join(normalized.split())
