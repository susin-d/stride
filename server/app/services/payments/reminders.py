"""Notifies users of payments that are due soon."""

from __future__ import annotations

import logging
import threading
from datetime import date, datetime, timedelta, timezone
from typing import Any

from app.db import SqlClient
from app.repositories.payments import PaymentRepository, list_reminders_until
from app.services.notifications import send_call_notification
from app.services.payments.dates import current_due_date, following_reminder
from app.services.user_time import user_zone

logger = logging.getLogger(__name__)

NOTIFICATION_TYPE = "payment_due"
# Reminders wait for the morning of the user
_FIRST_HOUR = 8


def _when(due: date, today: date) -> str:
    days = (due - today).days
    if days < 0:
        return "is overdue"
    if days == 0:
        return "is due today"
    return "is due tomorrow" if days == 1 else f"is due in {days} days"


def _message(payment: dict[str, Any], due: date) -> str:
    deadline = f"{'Renews' if payment['auto_pay'] else 'Due'} on {due.day} {due:%B %Y}"
    return deadline if payment["amount"] is None else f"{deadline} · {payment['currency']} {payment['amount']:,.2f}"


def _remind(database: SqlClient, payment: dict[str, Any], now: datetime) -> bool:
    user_id, remind_on = payment["user_id"], payment["remind_on"]
    local = now.astimezone(user_zone(database, user_id))
    today = local.date()
    if remind_on > today.isoformat() or local.hour < _FIRST_HOUR:
        return False
    following = following_reminder(payment, today)
    # Claimed before it is sent, so that no second process sends it too
    if not PaymentRepository(database, user_id).claim_reminder(
        payment["id"], remind_on, following.isoformat() if following else None
    ):
        return False
    due = current_due_date(payment, today)
    send_call_notification(
        database=database,
        target_user_id=user_id,
        title=f"{payment['title']} {_when(due, today)}",
        message=_message(payment, due),
        notification_type=NOTIFICATION_TYPE,
    )
    return True


def send_due_reminders(
    database: SqlClient, stop_event: threading.Event | None = None, now: datetime | None = None
) -> dict[str, Any]:
    """Send every reminder that is due. Safe to call from several processes at the same time."""
    now = now or datetime.now(timezone.utc)
    sent, errors = 0, []
    # It may already be tomorrow where the user is
    for payment in list_reminders_until(database, now.date() + timedelta(days=1)):
        if stop_event is not None and stop_event.is_set():
            break
        try:
            sent += _remind(database, payment, now)
        except Exception as error:  # noqa: BLE001 - one payment must not stop the others
            logger.exception("Reminder of payment %s failed", payment["id"])
            errors.append({"payment_id": payment["id"], "error": type(error).__name__})
    return {"job": "payment_reminders", "sent_count": sent, "errors": errors}
