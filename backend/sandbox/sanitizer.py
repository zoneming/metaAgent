from __future__ import annotations

from typing import Any

_ALLOWED_TOP_LEVEL_FIELDS = {"ok", "result", "error"}
_ALLOWED_ERROR_FIELDS = {"code", "message"}


def sanitize_execution_payload(payload: dict[str, Any]) -> dict[str, Any]:
    sanitized: dict[str, Any] = {}
    for field in _ALLOWED_TOP_LEVEL_FIELDS:
        if field not in payload:
            continue
        if field == "error":
            sanitized_error = _sanitize_error(payload.get("error"))
            if sanitized_error is not None:
                sanitized["error"] = sanitized_error
            continue
        sanitized[field] = _sanitize_scalar(payload[field])
    return sanitized


def _sanitize_error(value: Any) -> dict[str, str] | None:
    if not isinstance(value, dict):
        return None
    sanitized: dict[str, str] = {}
    for key in _ALLOWED_ERROR_FIELDS:
        current = value.get(key)
        if isinstance(current, str) and current.strip():
            sanitized[key] = current.strip()
    if "code" not in sanitized or "message" not in sanitized:
        return None
    return sanitized


def _sanitize_scalar(value: Any) -> Any:
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)

