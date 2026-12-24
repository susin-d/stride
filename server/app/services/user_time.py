"""The user's local time, and the times an AI model reads or writes in it."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime, timezone, tzinfo
from typing import Any
from zoneinfo import ZoneInfo

from app.db import SqlClient
from app.repositories import timetable as timetable_repo


def user_zone(database: SqlClient, user_id: str) -> ZoneInfo:
    return timetable_repo.get_preferences(database, user_id).zone


def describe_now(zone: ZoneInfo) -> str:
    """Such as "Friday 2026-12-25 14:05 (time zone Asia/Kolkata)"; the weekday lets a model resolve "next Monday"."""
    return f"{datetime.now(zone):%A %Y-%m-%d %H:%M} (time zone {zone.key})"


def to_utc(value: Any, zone: tzinfo) -> datetime:
    """Read an ISO time; one without an offset is the user's local time."""
    try:
        moment = value if isinstance(value, datetime) else datetime.fromisoformat(str(value).strip())
        return (moment if moment.tzinfo else moment.replace(tzinfo=zone)).astimezone(timezone.utc)
    except (ValueError, OverflowError) as error:
        raise ValueError(f"'{value}' is not an ISO 8601 date and time.") from error


def with_utc_times(item: dict[str, Any], fields: Iterable[str], zone: tzinfo) -> dict[str, Any]:
    """The item with its times in UTC, for a tool call: an unreadable time is an error the model can correct."""
    return item | {name: to_utc(item[name], zone).isoformat() for name in fields if item.get(name)}


def with_readable_utc_times(item: dict[str, Any], fields: Iterable[str], zone: tzinfo) -> dict[str, Any]:
    """The item with its times in UTC, for text that was read once: an unreadable time is left out."""
    result = dict(item)
    for name in fields:
        try:
            result[name] = to_utc(item[name], zone).isoformat() if item.get(name) else None
        except ValueError:
            result[name] = None
    return result
