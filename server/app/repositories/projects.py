"""Projects."""

from typing import Any

from sqlalchemy.exc import IntegrityError

from app.db import SqlClient
from app.db.sql.projects import PROJECTS
from app.repositories.record_links import count_project_tasks
from app.repositories.user_rows import UserRows
from app.schemas.workspace import ProjectCreate


class ProjectRepository:
    def __init__(self, database: SqlClient, user_id: str):
        self._database = database
        self._user_id = user_id
        self._rows = UserRows(database, PROJECTS, user_id)
        self.count = self._rows.count
        self.delete = self._rows.soft_delete
        self.restore = self._rows.restore

    def _with_tasks(self, projects: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Projects with linked tasks advance with them; the others keep the progress the user set."""
        counts = count_project_tasks(self._database, self._user_id, [project["id"] for project in projects])
        result = []
        for project in projects:
            total, done = counts.get(project["id"], (0, 0))
            progress = done * 100 // total if total else project["progress"]
            result.append({**project, "progress": progress, "task_count": total, "tasks_done": done})
        return result

    def list(self) -> list[dict[str, Any]]:
        with self._database.batch_transaction(self._user_id):
            return self._with_tasks(self._rows.list())

    def list_page(self, cursor: str | None, limit: int):
        with self._database.batch_transaction(self._user_id):
            rows, next_cursor, has_more = self._rows.page(cursor, limit)
            return self._with_tasks(rows), next_cursor, has_more

    def get(self, project_id: str) -> dict[str, Any] | None:
        with self._database.batch_transaction(self._user_id):
            row = self._rows.get(project_id)
            return self._with_tasks([row])[0] if row else None

    def create(self, project: ProjectCreate) -> dict[str, Any]:
        return self._rows.create(project.model_dump())

    def update(self, project_id: str, project: ProjectCreate) -> dict[str, Any] | None:
        return self._rows.update(project_id, project.model_dump())

    def restore_and_get(self, project_id: str) -> dict[str, Any] | None:
        with self._database.batch_transaction(self._user_id):
            row = self._rows.restore_and_get(project_id)
            return self._with_tasks([row])[0] if row else None

    def patch(self, project_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
        """Change the project, or create it: boards made in the browser get their id there."""
        with self._database.batch_transaction(self._user_id) as session:
            changed = self._rows.update(project_id, updates)
            if changed:
                return self._with_tasks([changed])[0]
            try:
                with session.begin_nested():
                    return self._rows.create({"name": project_id, "status": "Active", **updates}, row_id=project_id)
            except IntegrityError:
                return None  # it is deleted, or belongs to somebody else
