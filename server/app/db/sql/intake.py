"""Items waiting in the intake queue."""

from __future__ import annotations

from typing import Any

from app.db.sql.table import Table
from app.models import SchedulerIntakeItem


def intake_item_to_dict(item: SchedulerIntakeItem) -> dict[str, Any]:
    return {
        "id": item.id,
        "source": item.source,
        "source_ref_id": item.source_ref_id,
        "source_label": item.source_label,
        "raw_excerpt": item.raw_excerpt,
        "proposed_kind": item.proposed_kind,
        "title": item.title,
        "notes": item.notes,
        "due_date": item.due_date,
        "start_at": item.start_at.isoformat() if item.start_at else None,
        "end_at": item.end_at.isoformat() if item.end_at else None,
        "duration_minutes": item.duration_minutes,
        "priority": item.priority,
        "confidence": float(item.confidence),
        "conflict_summary": item.conflict_summary if isinstance(item.conflict_summary, list) else [],
        "status": item.status,
        "target_record_id": item.target_record_id,
        "payload": item.payload if isinstance(item.payload, dict) else {},
        "deleted": bool(item.deleted),
        "deleted_at": item.deleted_at.isoformat() if item.deleted_at else None,
        "created_at": item.created_at.isoformat() if item.created_at else "",
        "updated_at": item.updated_at.isoformat() if item.updated_at else "",
    }


INTAKE_ITEMS = Table(
    SchedulerIntakeItem,
    intake_item_to_dict,
    writable=frozenset(
        {
            "source", "source_ref_id", "source_label", "raw_excerpt", "proposed_kind", "title", "notes",
            "due_date", "start_at", "end_at", "duration_minutes", "priority", "confidence",
            "conflict_summary", "status", "target_record_id", "payload",
        }
    ),
)
