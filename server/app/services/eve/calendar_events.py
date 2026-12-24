"""Eve's calendar events: timetable blocks that do not belong to a task, with dates in the user's time zone."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from typing import Any

from app.db import SqlClient
from app.repositories import timetable as timetable_repo
from app.schemas.scheduler import SchedulerPreferences, TimetableBlockCreate, TimetableBlockUpdate
from app.services.eve.constants import MAX_RECORDS_PER_READ
from app.services.scheduler import create_block, delete_block, parse_dt, update_block

_DEFAULT_LENGTH = timedelta(hours=1)
_LISTED_PAST = timedelta(days=30)
_TIME_FIELDS = ("date", "time", "end_date")


def _is_event(block: dict[str, Any] | None) -> bool:
    return bool(block) and not block["todo_id"]


def _to_event(block: dict[str, Any], prefs: SchedulerPreferences) -> dict[str, Any]:
    start = parse_dt(block["start_at"]).astimezone(prefs.zone)
    end = parse_dt(block["end_at"]).astimezone(prefs.zone)
    last_moment = end - timedelta(microseconds=1)
    return {
        "id": block["id"],
        "title": block["title"],
        "date": start.date().isoformat(),
        "time": None if block["all_day"] else start.strftime("%H:%M"),
        "end_date": last_moment.date().isoformat(),
        "end_time": None if block["all_day"] else end.strftime("%H:%M"),
        "all_day": block["all_day"],
        "recurrence_rule": block["recurrence_rule"],
        "notes": block["description"],
        "source": block["source"],
    }


def _times(data: dict[str, Any], prefs: SchedulerPreferences, length: timedelta = _DEFAULT_LENGTH) -> dict[str, Any]:
    """Without a time the event takes whole days."""
    if not data.get("date"):
        raise ValueError("A date in YYYY-MM-DD format is required.")
    first = date.fromisoformat(str(data["date"])[:10])
    last = date.fromisoformat(str(data["end_date"])[:10]) if data.get("end_date") else first
    if last < first:
        raise ValueError("end_date must not be before date.")

    def at(day: date, clock: time) -> datetime:
        return datetime.combine(day, clock, tzinfo=prefs.zone).astimezone(timezone.utc)

    if not data.get("time"):
        return {"start_at": at(first, time()), "end_at": at(last + timedelta(days=1), time()), "all_day": True}
    clock = time.fromisoformat(str(data["time"]))
    return {"start_at": at(first, clock), "end_at": at(last, clock) + length, "all_day": False}


def list_events(database: SqlClient, user_id: str) -> list[dict[str, Any]]:
    """Coming events and those of the last weeks, earliest first."""
    prefs = timetable_repo.get_preferences(database, user_id)
    since = datetime.now(timezone.utc) - _LISTED_PAST
    blocks = [block for block in timetable_repo.list_blocks(database, user_id, since) if _is_event(block)]
    return [_to_event(block, prefs) for block in blocks[:MAX_RECORDS_PER_READ]]


def create_event(database: SqlClient, user_id: str, data: dict[str, Any]) -> dict[str, Any]:
    prefs = timetable_repo.get_preferences(database, user_id)
    payload = TimetableBlockCreate(
        title=str(data.get("title") or "").strip(),
        description=str(data.get("notes") or ""),
        block_type="event",
        source="eve",
        **_times(data, prefs),
    )
    return _to_event(create_block(database, user_id, payload), prefs)


def update_event(database: SqlClient, user_id: str, event_id: str, changes: dict[str, Any]) -> dict[str, Any] | None:
    block = timetable_repo.get_block(database, user_id, event_id)
    if not _is_event(block):
        return None
    prefs = timetable_repo.get_preferences(database, user_id)
    values: dict[str, Any] = {}
    if "title" in changes:
        values["title"] = changes["title"]
    if "notes" in changes:
        values["description"] = changes["notes"] or ""
    if any(name in changes for name in _TIME_FIELDS):
        values |= _moved(block, changes, prefs)
    if not values:
        raise ValueError("Nothing to change: use title, date, time, end_date or notes.")
    return _to_event(update_block(database, user_id, event_id, TimetableBlockUpdate(**values)), prefs)


def _moved(block: dict[str, Any], changes: dict[str, Any], prefs: SchedulerPreferences) -> dict[str, Any]:
    """The new times; an event that only moves stays as long as it was."""
    event = _to_event(block, prefs)
    wanted = {name: changes.get(name, event[name]) for name in ("date", "time")}
    if changes.get("end_date"):
        return _times({**wanted, "end_date": changes["end_date"]}, prefs)
    if bool(wanted["time"]) == block["all_day"]:
        return _times(wanted, prefs)
    if block["all_day"]:
        days = date.fromisoformat(event["end_date"]) - date.fromisoformat(event["date"])
        last = date.fromisoformat(str(wanted["date"])[:10]) + days
        return _times({**wanted, "end_date": last.isoformat()}, prefs)
    return _times(wanted, prefs, parse_dt(block["end_at"]) - parse_dt(block["start_at"]))


def delete_event(database: SqlClient, user_id: str, event_id: str) -> bool:
    return _is_event(timetable_repo.get_block(database, user_id, event_id)) and delete_block(
        database, user_id, event_id
    )


def restore_event(database: SqlClient, user_id: str, event_id: str) -> bool:
    return timetable_repo.restore_block(database, user_id, event_id)
