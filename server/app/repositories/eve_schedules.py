"""Things Eve does at a set time. Create and change them through ``services/eve_schedules.py``, which plans the runs."""

from datetime import datetime, timezone
from typing import Any

from app.db import SqlClient
from app.db.sql.eve import EVE_SCHEDULES, claim_due_schedule, list_due_schedules
from app.repositories.user_rows import UserRows

MAX_DUE_SCHEDULES = 500


class EveScheduleRepository:
    def __init__(self, database: SqlClient, user_id: str):
        self._database = database
        self._rows = UserRows(database, EVE_SCHEDULES, user_id)
        self.list = self._rows.list
        self.get = self._rows.get
        self.create = self._rows.create
        self.update = self._rows.update
        self.delete = self._rows.delete

    def claim(self, schedule_id: str, changes: dict[str, Any]) -> bool:
        """Write the changes to a due schedule; False when another process already did."""
        with self._database.transaction() as session:
            return claim_due_schedule(session, schedule_id, datetime.now(timezone.utc), changes)


def list_all_due_schedules(database: SqlClient) -> list[dict[str, Any]]:
    with database.transaction() as session:
        return list_due_schedules(session, datetime.now(timezone.utc), MAX_DUE_SCHEDULES)
