from __future__ import annotations

from dataclasses import asdict, is_dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from enum import Enum
from typing import Any

from pydantic import BaseModel


def serialize(value: Any) -> Any:
    """Convert wrapper models into MCP-safe JSON values."""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, Enum):
        return serialize(value.value)
    if isinstance(value, BaseModel):
        return serialize(value.model_dump(mode="json"))
    if is_dataclass(value) and not isinstance(value, type):
        return serialize(asdict(value))
    if isinstance(value, dict):
        return {str(key): serialize(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [serialize(item) for item in value]
    if hasattr(value, "__dict__"):
        return serialize(vars(value))
    raise TypeError(f"Unsupported response value: {type(value).__name__}")


def response_envelope(source_service: str, data: object) -> dict[str, Any]:
    return {
        "source_service": source_service,
        "retrieved_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        "data": serialize(data),
    }
