"""Notifications shown in the workspace."""

from datetime import datetime, timezone
from typing import Any

from app.db import SqlClient
from app.db.sql import notifications as notifications_sql
from app.db.sql.notifications import NOTIFICATIONS
from app.repositories.user_rows import UserRows
from app.schemas.workspace import NotificationUpdate


class NotificationRepository:
    def __init__(self, database: SqlClient, user_id: str):
        self._database = database
        self._user_id = user_id
        self._rows = UserRows(database, NOTIFICATIONS, user_id)
        self.list = self._rows.list
        self.list_page = self._rows.page
        self.count = self._rows.count
        self.get = self._rows.get
        self.delete = self._rows.soft_delete
        self.restore = self._rows.restore
        self.restore_and_get = self._rows.restore_and_get

    def create(
        self, type: str, title: str, message: str, time: str | None = None, unread: bool = True
    ) -> dict[str, Any]:
        shown_time = time or datetime.now(timezone.utc).strftime("%I:%M %p").lstrip("0")
        return self._rows.create(
            {"type": type, "title": title, "message": message, "time": shown_time, "read": not unread}
        )

    def update(self, notification_id: str, changes: NotificationUpdate) -> dict[str, Any] | None:
        values = changes.model_dump(exclude_unset=True)
        if values.get("unread") is not None:
            values["read"] = not values["unread"]
        return self._rows.update(notification_id, values)

    def mark_all_read(self) -> int:
        with self._database.transaction() as session:
            return notifications_sql.mark_all_read(session, self._user_id)



def delete_old_read_notifications(database: SqlClient, before: datetime, limit: int) -> int:
    """Remove read notifications of all users for good; returns how many."""
    with database.transaction() as session:
        return notifications_sql.delete_read_before(session, before, limit)
