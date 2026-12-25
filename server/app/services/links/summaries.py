"""What a linked record shows of itself: its title, a detail, a date and whether it is done."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from typing import Any

from app.schemas.record_link import RecordSummary
from app.services.payments.dates import current_due_date

Row = dict[str, Any]

_TASK_STATUSES = {"todo": "To do", "in_progress": "In progress", "done": "Done"}


def _task(row: Row, _: date) -> Row:
    status = _TASK_STATUSES.get(row["status"], row["status"])
    return {"title": row["title"], "detail": status, "date": row["due_date"], "done": row["completed"]}


def _payment(row: Row, today: date) -> Row:
    amount = "" if row["amount"] is None else f"{row['amount']:,.2f} {row['currency']}"
    due = current_due_date(row, today).isoformat()
    return {"title": row["title"], "detail": amount, "date": due, "done": row["completed"]}


_SUMMARIES: dict[str, Callable[[Row, date], Row]] = {
    "todos": _task,
    "projects": lambda row, _: {
        "title": row["name"], "detail": row["status"], "done": row["status"] == "Completed",
    },
    "milestones": lambda row, _: {"title": row["title"], "date": row["due_date"]},
    "contacts": lambda row, _: {"title": row["name"], "detail": row["company"] or row["email"] or row["phone"]},
    "documents": lambda row, _: {"title": row["name"], "detail": row["category"]},
    "jobs": lambda row, _: {
        "title": f"{row['role']} at {row['company']}",
        "detail": row["status"],
        "date": row["interview_date"] or row["deadline"],
    },
    "hackathons": lambda row, _: {"title": row["title"], "detail": row["organizer"], "date": row["starts_at"]},
    "payments": _payment,
    "calendar_events": lambda row, _: {
        "title": row["title"], "date": row["start_at"], "done": row["status"] == "completed",
    },
    "whatsapp_chats": lambda row, _: {"title": row["name"], "detail": "WhatsApp"},
    "calls": lambda row, _: {"title": "Call", "detail": row["status"].capitalize(), "date": row["created_at"]},
}


def summarize(kind: str, row: Row, today: date) -> RecordSummary:
    values = _SUMMARIES[kind](row, today)
    return RecordSummary(kind=kind, id=row["id"], **values | {"detail": values.get("detail") or ""})
