"""Tasks."""

from __future__ import annotations

from typing import Any

from app.db.sql.table import Table
from app.models import Todo


def todo_to_dict(t: Todo) -> dict[str, Any]:
    """Serialize Todo model as a dictionary."""
    return {
        "id": t.id,
        "title": t.title,
        "completed": t.completed,
        "status": t.status or "todo",
        "milestone_id": t.milestone_id,
        "due_date": t.due_date,
        "priority": t.priority,
        "duration_minutes": getattr(t, "duration_minutes", 30) or 30,
        "scheduled_start": t.scheduled_start.isoformat() if getattr(t, "scheduled_start", None) else None,
        "scheduled_end": t.scheduled_end.isoformat() if getattr(t, "scheduled_end", None) else None,
        "preferred_window": getattr(t, "preferred_window", "any") or "any",
        "energy_level": getattr(t, "energy_level", "medium") or "medium",
        "source": getattr(t, "source", "manual") or "manual",
        "source_ref_id": getattr(t, "source_ref_id", None),
        "auto_scheduled": bool(getattr(t, "auto_scheduled", False)),
        "locked": bool(getattr(t, "locked", False)),
        "deleted": t.deleted,
        "deleted_at": t.deleted_at.isoformat() if t.deleted_at else None,
        "created_at": t.created_at.isoformat() if t.created_at else "",
        "updated_at": t.updated_at.isoformat() if t.updated_at else "",
    }


TODOS = Table(
    Todo,
    todo_to_dict,
    writable=frozenset(
        {
            "title", "completed", "status", "milestone_id", "due_date", "priority", "duration_minutes",
            "scheduled_start", "scheduled_end", "preferred_window", "energy_level", "source",
            "source_ref_id", "auto_scheduled", "locked",
        }
    ),
)
