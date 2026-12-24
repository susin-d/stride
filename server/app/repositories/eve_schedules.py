"""Things Eve does at a set time."""

import logging
from datetime import datetime, timedelta, timezone, tzinfo
from typing import Any
from zoneinfo import ZoneInfo

from app.core.cron import CronExpression
from app.db import SqlClient
from app.db.sql.eve import EVE_SCHEDULES, claim_due_schedule, list_due_schedules
from app.repositories import timetable
from app.repositories.user_rows import UserRows
from app.schemas.eve_schedule import EveScheduleCreate, EveScheduleUpdate

logger = logging.getLogger(__name__)

MAX_DUE_SCHEDULES = 500


class EveScheduleRepository:
    def __init__(self, database: SqlClient, user_id: str):
        self._database = database
        self._user_id = user_id
        self._rows = UserRows(database, EVE_SCHEDULES, user_id)
        self.list = self._rows.list
        self.get = self._rows.get
        self.delete = self._rows.delete

    def _zone(self) -> tzinfo:
        """Where the user's clocks are, as chosen in the scheduler settings."""
        name = timetable.get_preferences(self._database, self._user_id).timezone
        try:
            return ZoneInfo(name)
        except (OSError, ValueError):  # not found, or not a time zone name
            logger.warning("User %s has the unknown time zone %r; using UTC.", self._user_id, name)
            return timezone.utc

    def _next_run(self, schedule_type: str, execute_at: str | None, cron_expression: str | None) -> str:
        now = datetime.now(timezone.utc)
        if schedule_type == "one_time":
            return execute_at or (now + timedelta(hours=1)).isoformat()
        if cron_expression:
            try:
                return CronExpression(cron_expression).next_after(now, self._zone()).isoformat()
            except ValueError as error:
                # Saved before expressions were checked: these have always run once a day
                logger.warning("Schedule of user %s runs daily: %s", self._user_id, error)
        return (now + timedelta(days=1)).isoformat()

    def create(self, payload: EveScheduleCreate) -> dict[str, Any]:
        next_run = self._next_run(payload.schedule_type, payload.execute_at, payload.cron_expression)
        return self._rows.create({**payload.model_dump(), "next_run_at": next_run})

    def update(self, schedule_id: str, updates: EveScheduleUpdate) -> dict[str, Any] | None:
        existing = self.get(schedule_id)
        if existing is None:
            return None
        changes = updates.model_dump(exclude_unset=True)
        planned = {**existing, **changes}
        changes["next_run_at"] = self._next_run(
            planned["schedule_type"], planned["execute_at"], planned["cron_expression"]
        )
        return self._rows.update(schedule_id, changes)

    def _after_run(self, schedule: dict[str, Any]) -> dict[str, Any]:
        changes: dict[str, Any] = {"last_run_at": datetime.now(timezone.utc)}
        if schedule["schedule_type"] == "one_time":
            return {**changes, "enabled": False, "next_run_at": None}
        next_run = self._next_run("recurring", None, schedule["cron_expression"])
        return {**changes, "next_run_at": datetime.fromisoformat(next_run)}

    def mark_executed(self, schedule_id: str) -> dict[str, Any] | None:
        schedule = self.get(schedule_id)
        return self._rows.update(schedule_id, self._after_run(schedule)) if schedule else None

    def claim(self, schedule: dict[str, Any]) -> bool:
        """Move a due schedule on to its next time; False when another process already did."""
        changes = self._after_run(schedule)
        with self._database.transaction() as session:
            return claim_due_schedule(session, schedule["id"], datetime.now(timezone.utc), changes)


def list_all_due_schedules(database: SqlClient) -> list[dict[str, Any]]:
    with database.transaction() as session:
        return list_due_schedules(session, datetime.now(timezone.utc), MAX_DUE_SCHEDULES)
