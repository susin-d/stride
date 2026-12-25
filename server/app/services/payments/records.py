"""Creating, changing and paying payments. Functions return None when the user has no such payment."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from app.db import SqlClient
from app.repositories.payments import PaymentRepository
from app.schemas.payment import PaymentCreate, PaymentResponse, PaymentUpdate
from app.services.payments.dates import ONE_TIME, current_due_date, first_reminder, next_due_date
from app.services.user_time import user_zone

# A change to one of these sets the reminder again; renaming a payment must not repeat it.
_REMINDER_FIELDS = ("due_date", "repeats", "auto_pay", "reminder_days", "completed")


def _today(database: SqlClient, user_id: str) -> date:
    return datetime.now(user_zone(database, user_id)).date()


def _iso(day: date | None) -> str | None:
    return day.isoformat() if day else None


def _response(row: dict[str, Any], today: date) -> PaymentResponse:
    return PaymentResponse(**row | {"due_date": current_due_date(row, today)})


def list_payments_page(
    database: SqlClient, user_id: str, cursor: str | None, limit: int
) -> tuple[list[PaymentResponse], str | None, bool]:
    today = _today(database, user_id)
    rows, next_cursor, has_more = PaymentRepository(database, user_id).list_page(cursor, limit)
    return [_response(row, today) for row in rows], next_cursor, has_more


def list_payments(database: SqlClient, user_id: str) -> list[PaymentResponse]:
    today = _today(database, user_id)
    return [_response(row, today) for row in PaymentRepository(database, user_id).list()]


def create_payment(database: SqlClient, user_id: str, payment: PaymentCreate) -> PaymentResponse:
    today = _today(database, user_id)
    values = payment.model_dump(mode="json") | {"billing_day": payment.due_date.day, "completed": False}
    values["remind_on"] = _iso(first_reminder(values, today))
    return _response(PaymentRepository(database, user_id).create(values), today)


def _save(
    repository: PaymentRepository, row: dict[str, Any], changes: dict[str, Any], today: date
) -> PaymentResponse | None:
    # Compare with the deadline the user saw, which may be later than the stored one
    before = row | {"due_date": current_due_date(row, today).isoformat()}
    after = before | changes
    if after["repeats"] != ONE_TIME:
        after["completed"] = False
    if after["due_date"] != before["due_date"] and "billing_day" not in changes:
        after["billing_day"] = date.fromisoformat(after["due_date"]).day
    if any(after[name] != before[name] for name in _REMINDER_FIELDS):
        after["remind_on"] = _iso(first_reminder(after, today))
    saved = repository.update(row["id"], after)
    return _response(saved, today) if saved else None


def update_payment(
    database: SqlClient, user_id: str, payment_id: str, changes: PaymentUpdate
) -> PaymentResponse | None:
    repository = PaymentRepository(database, user_id)
    row = repository.get(payment_id)
    if row is None:
        return None
    return _save(repository, row, changes.model_dump(mode="json", exclude_unset=True), _today(database, user_id))


def mark_paid(database: SqlClient, user_id: str, payment_id: str) -> PaymentResponse | None:
    """A repeating payment moves on to its next deadline; a one-time payment is finished."""
    repository = PaymentRepository(database, user_id)
    row = repository.get(payment_id)
    if row is None:
        return None
    today = _today(database, user_id)
    changes: dict[str, Any] = {"last_paid_on": today.isoformat()}
    if row["repeats"] == ONE_TIME:
        changes["completed"] = True
    else:
        due = next_due_date(current_due_date(row, today), row["repeats"], row["billing_day"])
        changes |= {"due_date": due.isoformat(), "billing_day": row["billing_day"]}
    return _save(repository, row, changes, today)


def delete_payment(database: SqlClient, user_id: str, payment_id: str) -> bool:
    repository = PaymentRepository(database, user_id)
    return repository.get(payment_id) is not None and repository.delete(payment_id)


def restore_payment(database: SqlClient, user_id: str, payment_id: str) -> PaymentResponse | None:
    repository = PaymentRepository(database, user_id)
    repository.restore(payment_id)
    row = repository.get(payment_id)
    return _response(row, _today(database, user_id)) if row else None
