"""Job applications."""

from typing import Any

from app.db import SqlClient
from app.db.sql.jobs import JOBS
from app.repositories.user_rows import UserRows
from app.schemas.workspace import JobCreate


class JobRepository:
    def __init__(self, database: SqlClient, user_id: str):
        self._rows = UserRows(database, JOBS, user_id)
        self.list = self._rows.list
        self.list_page = self._rows.page
        self.count = self._rows.count
        self.count_by = self._rows.count_by
        self.get = self._rows.get
        self.update = self._rows.update
        self.delete = self._rows.soft_delete
        self.restore = self._rows.restore
        self.restore_and_get = self._rows.restore_and_get

    def create(self, job: JobCreate) -> dict[str, Any]:
        return self._rows.create(job.model_dump())
