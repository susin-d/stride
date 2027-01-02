"""Focus sessions SQL table mapping."""

from __future__ import annotations

from typing import Any

from app.db.sql.table import Table
from app.db.sql.values import iso
from app.models.focus import FocusSession


def focus_session_to_dict(s: FocusSession) -> dict[str, Any]:
    return {
        "id": s.id,
        "todo_id": s.todo_id,
        "block_id": s.block_id,
        "title": s.title,
        "planned_minutes": s.planned_minutes,
        "actual_minutes": s.actual_minutes,
        "started_at": iso(s.started_at),
        "ended_at": iso(s.ended_at),
        "completed": bool(s.completed),
        "notes": s.notes or "",
        "created_at": iso(s.created_at),
        "updated_at": iso(s.updated_at),
    }


FOCUS_SESSIONS = Table(
    FocusSession,
    focus_session_to_dict,
    writable=frozenset(
        {
            "todo_id",
            "block_id",
            "title",
            "planned_minutes",
            "actual_minutes",
            "started_at",
            "ended_at",
            "completed",
            "notes",
        }
    ),
)
