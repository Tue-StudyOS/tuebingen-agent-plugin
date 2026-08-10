from __future__ import annotations

import json
from collections.abc import Iterable
from decimal import Decimal, InvalidOperation
from typing import Any

from tuebingen_plugin.serialization import serialize

_PASSED = {"be", "bestanden", "passed"}


def derive_academic_progress(records: Iterable[object]) -> dict[str, Any]:
    """Sum only numeric credits backed by an explicit passed status."""
    total = Decimal(0)
    evidence: list[dict[str, Any]] = []
    serialized_records: list[dict[str, Any]] = []
    seen: set[str] = set()
    for record in records:
        payload = serialize(record)
        if not isinstance(payload, dict):
            continue
        serialized_records.append(payload)
        status = payload.get("status")
        credits = payload.get("cp")
        if not isinstance(status, str) or status.strip().casefold() not in _PASSED:
            continue
        parsed = _decimal(credits)
        if parsed is None:
            continue
        key = json.dumps(payload, sort_keys=True, default=str)
        if key in seen:
            continue
        seen.add(key)
        total += parsed
        evidence.append(payload)
    verified: int | float = int(total) if total == total.to_integral() else float(total)
    return {
        "earned_credits": verified if evidence else None,
        "verified_passed_credits": verified,
        "enrolled_credits": None,
        "planned_credits": None,
        "derived_from": "alma_exam_overview",
        "evidence": evidence,
        "records": serialized_records,
    }


def _decimal(value: object) -> Decimal | None:
    if not isinstance(value, (str, int, float, Decimal)):
        return None
    try:
        return Decimal(str(value).strip().replace(",", "."))
    except InvalidOperation:
        return None
