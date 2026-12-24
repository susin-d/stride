"""Milestones."""

from __future__ import annotations

from typing import Any

from app.db.sql.table import Table
from app.models import Milestone


def milestone_to_dict(m: Milestone) -> dict[str, Any]:
    """Serialize Milestone model as a dictionary."""
    return {
        "id": m.id,
        "title": m.title,
        "due_date": m.due_date,
        "progress_current": m.progress_current,
        "progress_target": m.progress_target,
        "progress_unit": m.progress_unit,
        "deleted": m.deleted,
        "deleted_at": m.deleted_at.isoformat() if m.deleted_at else None,
        "created_at": m.created_at.isoformat() if m.created_at else "",
        "updated_at": m.updated_at.isoformat() if m.updated_at else "",
    }


MILESTONES = Table(
    Milestone,
    milestone_to_dict,
    writable=frozenset(
        {
            "title", "due_date", "progress_current", "progress_target", "progress_unit",
        }
    ),
)
