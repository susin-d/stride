"""Projects."""

from typing import Any

from sqlalchemy.exc import IntegrityError

from app.db import SqlClient
from app.db.sql.projects import PROJECTS
from app.repositories.user_rows import UserRows
from app.schemas.workspace import ProjectCreate


class ProjectRepository:
    def __init__(self, database: SqlClient, user_id: str):
        self._rows = UserRows(database, PROJECTS, user_id)
        self.list = self._rows.list
        self.list_page = self._rows.page
        self.count = self._rows.count
        self.get = self._rows.get
        self.delete = self._rows.soft_delete
        self.restore = self._rows.restore

    def create(self, project: ProjectCreate) -> dict[str, Any]:
        return self._rows.create(project.model_dump())

    def update(self, project_id: str, project: ProjectCreate) -> dict[str, Any] | None:
        return self._rows.update(project_id, project.model_dump())

    def patch(self, project_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
        """Change the project, or create it: boards made in the browser get their id there."""
        changed = self._rows.update(project_id, updates)
        if changed:
            return changed
        try:
            return self._rows.create({"name": project_id, "status": "Active", **updates}, row_id=project_id)
        except IntegrityError:
            return None  # it is deleted, or belongs to somebody else
