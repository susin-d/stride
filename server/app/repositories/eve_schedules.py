"""Things Eve does at a set time."""

from datetime import datetime, timedelta, timezone
from typing import Any

from app.db import SqlClient
from app.db.sql.eve import EVE_SCHEDULES, list_due_schedules
from app.repositories.user_rows import UserRows
from app.schemas.eve_schedule import EveScheduleCreate, EveScheduleUpdate

MAX_DUE_SCHEDULES = 500


def _compute_next_run(
    schedule_type: str,
    execute_at: str | None,
    cron_expression: str | None,
) -> str:
    now = datetime.now(timezone.utc)
    if schedule_type == "one_time":
        if execute_at:
            return execute_at
        return (now + timedelta(hours=1)).isoformat()

    # Recurring cron estimation
    if cron_expression:
        parts = cron_expression.strip().split()
        if len(parts) == 5:
            # Simple interval estimation for common crons
            if parts[0].startswith("*/"):
                try:
                    mins = int(parts[0].replace("*/", ""))
                    return (now + timedelta(minutes=mins)).isoformat()
                except ValueError:
                    pass
            elif parts[1].startswith("*/"):
                try:
                    hrs = int(parts[1].replace("*/", ""))
                    return (now + timedelta(hours=hrs)).isoformat()
                except ValueError:
                    pass

    # Default 24h recurring schedule interval
    return (now + timedelta(days=1)).isoformat()


class EveScheduleRepository:
    def __init__(self, database: SqlClient, user_id: str):
        self._rows = UserRows(database, EVE_SCHEDULES, user_id)
        self.list = self._rows.list
        self.get = self._rows.get
        self.delete = self._rows.delete

    def create(self, payload: EveScheduleCreate) -> dict[str, Any]:
        next_run = _compute_next_run(payload.schedule_type, payload.execute_at, payload.cron_expression)
        return self._rows.create({**payload.model_dump(), "next_run_at": next_run})

    def update(self, schedule_id: str, updates: EveScheduleUpdate) -> dict[str, Any] | None:
        existing = self.get(schedule_id)
        if existing is None:
            return None
        changes = updates.model_dump(exclude_unset=True)
        planned = {**existing, **changes}
        changes["next_run_at"] = _compute_next_run(
            planned["schedule_type"], planned["execute_at"], planned["cron_expression"]
        )
        return self._rows.update(schedule_id, changes)

    def mark_executed(self, schedule_id: str) -> dict[str, Any] | None:
        schedule = self.get(schedule_id)
        if schedule is None:
            return None
        changes: dict[str, Any] = {"last_run_at": datetime.now(timezone.utc)}
        if schedule["schedule_type"] == "one_time":
            changes.update(enabled=False, next_run_at=None)
        else:
            changes["next_run_at"] = _compute_next_run(
                schedule["schedule_type"], schedule["execute_at"], schedule["cron_expression"]
            )
        return self._rows.update(schedule_id, changes)


def list_all_due_schedules(database: SqlClient) -> list[dict[str, Any]]:
    with database.transaction() as session:
        return list_due_schedules(session, datetime.now(timezone.utc), MAX_DUE_SCHEDULES)
