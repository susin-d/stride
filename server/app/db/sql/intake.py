"""Items waiting in the intake queue."""

from __future__ import annotations

from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.db.sql.table import Table
from app.db.sql.values import iso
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
        "start_at": iso(item.start_at),
        "end_at": iso(item.end_at),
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


def items_of_source_ref(session: Session, user_id: str, source: str, source_ref_id: str) -> list[SchedulerIntakeItem]:
    """Items made from one message or feed; several from the same one have ``:<suffix>`` after its reference."""
    reference = SchedulerIntakeItem.source_ref_id
    statement = select(SchedulerIntakeItem).where(
        SchedulerIntakeItem.user_id == user_id,
        SchedulerIntakeItem.deleted.is_(False),
        SchedulerIntakeItem.source == source,
        or_(reference == source_ref_id, reference.startswith(f"{source_ref_id}:", autoescape=True)),
    )
    return list(session.scalars(statement.order_by(SchedulerIntakeItem.created_at)))
