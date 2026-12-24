"""Convert plain Python and JSON values into what a column stores."""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import JSON, Column, DateTime, String


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def json_safe(value: Any) -> Any:
    """Replace dates inside a JSON value by their ISO text."""
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, dict):
        return {key: json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(item) for item in value]
    return value


def parse_time(text: str) -> datetime:
    """Read an ISO time; anything unreadable counts as now."""
    try:
        moment = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    except ValueError:
        return utc_now()
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def column_value(column: Column, value: Any) -> Any:
    if value is None:
        return None
    if isinstance(column.type, DateTime):
        return parse_time(value) if isinstance(value, str) else value
    if isinstance(column.type, JSON):
        return json_safe(value)
    if isinstance(column.type, String) and isinstance(value, date):
        return value.isoformat()
    return value


def iso(moment: datetime | None) -> str | None:
    """SQLite returns times without their zone; they are UTC, and browsers would take them for local time."""
    if moment is None:
        return None
    return (moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)).isoformat()
