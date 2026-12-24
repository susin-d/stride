"""When a payment is due next, and when to remind of it. Works on payment rows as dictionaries."""

from __future__ import annotations

from calendar import monthrange
from datetime import date, timedelta
from typing import Any

ONE_TIME = "none"
_WEEKLY = "weekly"
_MONTHS = {"monthly": 1, "quarterly": 3, "yearly": 12}


def next_due_date(due: date, repeats: str, billing_day: int) -> date:
    """The deadline after this one. A month without the billing day uses its last day."""
    if repeats == _WEEKLY:
        return due + timedelta(weeks=1)
    month_index = due.year * 12 + due.month - 1 + _MONTHS[repeats]
    year, month = month_index // 12, month_index % 12 + 1
    return date(year, month, min(billing_day, monthrange(year, month)[1]))


def current_due_date(payment: dict[str, Any], today: date) -> date:
    """The open deadline. Payments that renew by themselves are never overdue: they move on after their date."""
    due = date.fromisoformat(payment["due_date"])
    if payment["auto_pay"] and payment["repeats"] != ONE_TIME:
        while due < today:
            due = next_due_date(due, payment["repeats"], payment["billing_day"])
    return due


def first_reminder(payment: dict[str, Any], today: date) -> date | None:
    """The day to remind of the open deadline."""
    if payment["completed"] or payment["reminder_days"] is None:
        return None
    return current_due_date(payment, today) - timedelta(days=payment["reminder_days"])


def following_reminder(payment: dict[str, Any], today: date) -> date | None:
    """The reminder after the one for the open deadline.

    Only payments that renew by themselves have one; the others wait until they are marked as paid.
    """
    if not payment["auto_pay"] or payment["repeats"] == ONE_TIME:
        return None
    due = current_due_date(payment, today)
    following = next_due_date(due, payment["repeats"], payment["billing_day"])
    # Not before the open deadline has passed, or a long notice would remind of that one again
    return max(following - timedelta(days=payment["reminder_days"]), due + timedelta(days=1))
