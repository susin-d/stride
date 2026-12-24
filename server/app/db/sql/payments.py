"""Subscriptions and payments."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.db.sql.table import Table
from app.db.sql.values import iso
from app.models import Payment


def payment_to_dict(p: Payment) -> dict[str, Any]:
    """Serialize Payment model as a dictionary."""
    return {
        "id": p.id,
        "user_id": p.user_id,
        "title": p.title,
        "kind": p.kind,
        "amount": p.amount,
        "currency": p.currency,
        "due_date": p.due_date,
        "repeats": p.repeats,
        "billing_day": p.billing_day,
        "auto_pay": p.auto_pay,
        "reminder_days": p.reminder_days,
        "remind_on": p.remind_on,
        "last_paid_on": p.last_paid_on,
        "completed": p.completed,
        "created_at": iso(p.created_at),
        "updated_at": iso(p.updated_at),
    }


PAYMENTS = Table(
    Payment,
    payment_to_dict,
    writable=frozenset(
        {
            "title", "kind", "amount", "currency", "due_date", "repeats", "billing_day", "auto_pay",
            "reminder_days", "remind_on", "last_paid_on", "completed",
        }
    ),
)


def list_reminders_until(session: Session, day: str, limit: int) -> list[dict[str, Any]]:
    """Payments of all users with a reminder on or before this day, earliest first."""
    statement = (
        select(Payment)
        .where(Payment.deleted.is_(False), Payment.remind_on <= day)
        .order_by(Payment.remind_on, Payment.id)
        .limit(limit)
    )
    return [payment_to_dict(payment) for payment in session.scalars(statement)]


def claim_reminder(session: Session, payment_id: str, remind_on: str, next_remind_on: str | None) -> bool:
    """Move on to the next reminder; False when it was changed or claimed in the meantime."""
    statement = (
        update(Payment)
        .where(Payment.id == payment_id, Payment.remind_on == remind_on, Payment.deleted.is_(False))
        .values(remind_on=next_remind_on)
    )
    return session.execute(statement).rowcount > 0
