"""Payment data access — subscriptions and payments with a deadline."""

from datetime import date
from typing import Any

from app.core.rls import set_rls_user
from app.db import SqlClient
from app.db.sql import payments as payments_sql
from app.db.sql.payments import PAYMENTS
from app.repositories.user_rows import UserRows

MAX_REMINDERS = 200


class PaymentRepository:
    def __init__(self, database: SqlClient, user_id: str):
        self._database = database
        self._user_id = user_id
        rows = UserRows(database, PAYMENTS, user_id)
        self.list = rows.list
        self.list_page = rows.page
        self.get = rows.get
        self.create = rows.create
        self.update = rows.update
        self.delete = rows.soft_delete
        self.restore = rows.restore

    def claim_reminder(self, payment_id: str, remind_on: str, next_remind_on: str | None) -> bool:
        with self._database.transaction() as session:
            set_rls_user(session, self._user_id)
            return payments_sql.claim_reminder(session, payment_id, remind_on, next_remind_on)


def list_reminders_until(database: SqlClient, day: date) -> list[dict[str, Any]]:
    """Payments of all users with a reminder on or before this day."""
    with database.transaction() as session:
        return payments_sql.list_reminders_until(session, day.isoformat(), MAX_REMINDERS)
