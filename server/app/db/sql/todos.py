"""Tasks."""

from __future__ import annotations

from typing import Any

from app.db.sql.table import Table
from app.db.sql.values import iso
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
        "scheduled_start": iso(t.scheduled_start),
        "scheduled_end": iso(t.scheduled_end),
        "preferred_window": getattr(t, "preferred_window", "any") or "any",
        "energy_level": getattr(t, "energy_level", "medium") or "medium",
        "source": getattr(t, "source", "manual") or "manual",
        "source_ref_id": getattr(t, "source_ref_id", None),
        "auto_scheduled": bool(getattr(t, "auto_scheduled", False)),
        "locked": bool(getattr(t, "locked", False)),
        "description": getattr(t, "description", "") or "",
        "parent_id": getattr(t, "parent_id", None),
        "recurrence_rule": getattr(t, "recurrence_rule", None),
        "depends_on": list(getattr(t, "depends_on", None) or []),
        "actual_minutes": int(getattr(t, "actual_minutes", 0) or 0),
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
            "source_ref_id", "auto_scheduled", "locked", "description", "parent_id",
            "recurrence_rule", "depends_on", "actual_minutes",
        }
    ),
)
