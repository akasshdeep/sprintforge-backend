from __future__ import annotations

import re
from datetime import date, datetime, timezone
from typing import Any, Iterable

from .errors import ValidationError


EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
SLUG_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def require_string(
    payload: dict[str, Any],
    field: str,
    *,
    min_length: int = 1,
    max_length: int = 255,
) -> str:
    value = payload.get(field)
    if not isinstance(value, str):
        raise ValidationError(f"{field} must be a string", {"field": field})
    value = value.strip()
    if len(value) < min_length or len(value) > max_length:
        raise ValidationError(
            f"{field} must be between {min_length} and {max_length} characters",
            {"field": field},
        )
    return value


def optional_string(payload: dict[str, Any], field: str, *, max_length: int = 2000) -> str | None:
    value = payload.get(field)
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValidationError(f"{field} must be a string", {"field": field})
    value = value.strip()
    if len(value) > max_length:
        raise ValidationError(f"{field} must not exceed {max_length} characters", {"field": field})
    return value


def validate_email(value: str) -> str:
    normalized = value.strip().lower()
    if len(normalized) > 254 or not EMAIL_PATTERN.fullmatch(normalized):
        raise ValidationError("email must be a valid address", {"field": "email"})
    return normalized


def validate_password(value: str) -> str:
    if len(value) < 10 or len(value) > 128:
        raise ValidationError("password must be between 10 and 128 characters", {"field": "password"})
    if not re.search(r"[A-Za-z]", value) or not re.search(r"\d", value):
        raise ValidationError("password must contain a letter and a number", {"field": "password"})
    return value


def validate_choice(value: Any, field: str, allowed: Iterable[str]) -> str:
    choices = tuple(allowed)
    if value not in choices:
        raise ValidationError(f"{field} must be one of: {', '.join(choices)}", {"field": field})
    return str(value)


def validate_due_date(value: Any) -> str | None:
    if value in (None, ""):
        return None
    if not isinstance(value, str):
        raise ValidationError("due_date must be an ISO date", {"field": "due_date"})
    try:
        date.fromisoformat(value)
    except ValueError as exc:
        raise ValidationError("due_date must use YYYY-MM-DD format", {"field": "due_date"}) from exc
    return value


def validate_slug(value: str) -> str:
    if len(value) > 80 or not SLUG_PATTERN.fullmatch(value):
        raise ValidationError(
            "slug must contain lowercase letters, digits, and single hyphens",
            {"field": "slug"},
        )
    return value


def parse_positive_int(value: str | None, default: int, maximum: int) -> int:
    if value is None:
        return default
    try:
        parsed = int(value)
    except ValueError as exc:
        raise ValidationError("pagination values must be integers") from exc
    if parsed < 1 or parsed > maximum:
        raise ValidationError(f"pagination value must be between 1 and {maximum}")
    return parsed

