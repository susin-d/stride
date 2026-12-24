"""When Eve's schedules run: once at a time, or again and again by a cron expression in the user's time zone."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone, tzinfo
from typing import Any

from app.core.cron_expression import CronExpression
from app.db import SqlClient
from app.repositories.eve_schedules import EveScheduleRepository
from app.schemas.eve_schedule import EveScheduleCreate, EveScheduleUpdate
from app.services.user_time import to_utc, user_zone
from app.services.workspace_cache import forget_cached_records

logger = logging.getLogger(__name__)

_DEFAULT_DELAY = timedelta(hours=1)
_TIMING_FIELDS = frozenset({"schedule_type", "execute_at", "cron_expression"})


def _next_run(schedule: dict[str, Any], zone: tzinfo) -> datetime:
    now = datetime.now(timezone.utc)
    if schedule["schedule_type"] == "one_time":
        return to_utc(schedule["execute_at"], timezone.utc) if schedule["execute_at"] else now + _DEFAULT_DELAY
    if not schedule["cron_expression"]:
        raise ValueError("A recurring schedule needs a cron expression, such as '0 9 * * *' for every day at 9:00.")
    return CronExpression.parse(schedule["cron_expression"]).next_after(now, zone)


def _with_utc_time(values: dict[str, Any], zone: tzinfo) -> dict[str, Any]:
    """A time without an offset is the user's local time."""
    return values | {"execute_at": to_utc(values["execute_at"], zone)} if values.get("execute_at") else values


def create_schedule(database: SqlClient, user_id: str, payload: EveScheduleCreate) -> dict[str, Any]:
    """Raises ValueError when the time or the cron expression is unreadable."""
    zone = user_zone(database, user_id)
    values = _with_utc_time(payload.model_dump(), zone)
    created = EveScheduleRepository(database, user_id).create({**values, "next_run_at": _next_run(values, zone)})
    forget_cached_records(user_id, "eve_schedules")
    return created


def update_schedule(
    database: SqlClient, user_id: str, schedule_id: str, updates: EveScheduleUpdate
) -> dict[str, Any] | None:
    """Raises ValueError when the time or the cron expression is unreadable."""
    repository = EveScheduleRepository(database, user_id)
    existing = repository.get(schedule_id)
    if existing is None:
        return None
    zone = user_zone(database, user_id)
    changes = _with_utc_time(updates.model_dump(exclude_unset=True), zone)
    # Turned on again, a schedule must not catch up on the runs it missed; other changes leave the next run alone
    if changes.keys() & _TIMING_FIELDS or (changes.get("enabled") and not existing["enabled"]):
        changes["next_run_at"] = _next_run({**existing, **changes}, zone)
    updated = repository.update(schedule_id, changes)
    forget_cached_records(user_id, "eve_schedules")
    return updated


def _after_run(database: SqlClient, user_id: str, schedule: dict[str, Any]) -> dict[str, Any]:
    changes: dict[str, Any] = {"last_run_at": datetime.now(timezone.utc), "enabled": False, "next_run_at": None}
    if schedule["schedule_type"] != "one_time":
        try:
            next_run = _next_run(schedule, user_zone(database, user_id))
            changes.update(enabled=schedule["enabled"], next_run_at=next_run)
        except ValueError as error:
            # Left due, it would run again on every check
            logger.warning("Eve schedule %s is turned off: %s", schedule["id"], error)
    return changes


def claim_due(database: SqlClient, schedule: dict[str, Any]) -> bool:
    """Move a due schedule on to its next time; False when another process already did."""
    user_id = schedule["user_id"]
    changes = _after_run(database, user_id, schedule)
    claimed = EveScheduleRepository(database, user_id).claim(schedule["id"], changes)
    forget_cached_records(user_id, "eve_schedules")
    return claimed


def mark_executed(database: SqlClient, user_id: str, schedule_id: str) -> dict[str, Any] | None:
    repository = EveScheduleRepository(database, user_id)
    schedule = repository.get(schedule_id)
    if schedule is None:
        return None
    updated = repository.update(schedule_id, _after_run(database, user_id, schedule))
    forget_cached_records(user_id, "eve_schedules")
    return updated


def replan_recurring(database: SqlClient, user_id: str) -> None:
    """Move the next runs to a new time zone of the user."""
    repository = EveScheduleRepository(database, user_id)
    zone = user_zone(database, user_id)
    for schedule in repository.list(schedule_type="recurring", enabled=True):
        try:
            repository.update(schedule["id"], {"next_run_at": _next_run(schedule, zone)})
        except ValueError as error:
            logger.warning("Eve schedule %s keeps its next run: %s", schedule["id"], error)
    forget_cached_records(user_id, "eve_schedules")
