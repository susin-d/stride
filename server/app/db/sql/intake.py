"""SQL handlers for 'users/{user_id}/scheduler_intake_items'."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.sql._shared import coerce_model_value
from app.db.sql.query import SqlSnapshot
from app.models import SchedulerIntakeItem

if TYPE_CHECKING:
    from app.db.sql.query import SqlQuery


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


def get_intake_item_doc(session: Session, user_id: str, doc_id: str) -> SqlSnapshot:
    item = session.get(SchedulerIntakeItem, doc_id)
    if not item or item.user_id != user_id:
        return SqlSnapshot(doc_id, None, exists=False)
    return SqlSnapshot(doc_id, intake_item_to_dict(item))


def set_intake_item_doc(
    session: Session,
    user_id: str,
    doc_id: str,
    data: dict[str, Any],
    merge: bool = False,
) -> None:
    item = session.get(SchedulerIntakeItem, doc_id)
    if not item:
        item = SchedulerIntakeItem(
            id=doc_id,
            user_id=user_id,
            source=str(data.get("source") or "quick_drop"),
            source_ref_id=data.get("source_ref_id"),
            source_label=str(data.get("source_label") or ""),
            raw_excerpt=str(data.get("raw_excerpt") or ""),
            proposed_kind=str(data.get("proposed_kind") or "todo"),
            title=str(data.get("title") or "Untitled"),
            notes=str(data.get("notes") or ""),
            due_date=data.get("due_date"),
            start_at=coerce_model_value("start_at", data.get("start_at")),
            end_at=coerce_model_value("end_at", data.get("end_at")),
            duration_minutes=int(data.get("duration_minutes") or 30),
            priority=str(data.get("priority") or "medium"),
            confidence=float(data.get("confidence") if data.get("confidence") is not None else 0.8),
            conflict_summary=data.get("conflict_summary") if isinstance(data.get("conflict_summary"), list) else [],
            status=str(data.get("status") or "pending"),
            target_record_id=data.get("target_record_id"),
            payload=data.get("payload") if isinstance(data.get("payload"), dict) else {},
        )
        session.add(item)
    else:
        if item.user_id != user_id:
            raise PermissionError("Not owner")
        _ALLOWED = {
            "source_label",
            "raw_excerpt",
            "proposed_kind",
            "title",
            "notes",
            "due_date",
            "start_at",
            "end_at",
            "duration_minutes",
            "priority",
            "confidence",
            "conflict_summary",
            "status",
            "target_record_id",
            "payload",
            "deleted",
            "deleted_at",
        }
        for k, val in data.items():
            if k in _ALLOWED and hasattr(item, k):
                setattr(item, k, coerce_model_value(k, val))
    session.commit()


def delete_intake_item_doc(session: Session, doc_id: str, user_id: str | None = None) -> None:
    item = session.get(SchedulerIntakeItem, doc_id)
    if not item:
        return
    if user_id is not None and item.user_id != user_id:
        return
    session.delete(item)
    session.commit()


def query_intake_items(session: Session, user_id: str, query: SqlQuery) -> list[SqlSnapshot]:
    stmt = select(SchedulerIntakeItem).where(SchedulerIntakeItem.user_id == user_id)
    has_deleted = any(f[0] == "deleted" for f in query.filters)
    if not has_deleted:
        stmt = stmt.where(SchedulerIntakeItem.deleted == False)  # noqa: E712
    for field, op, val in query.filters:
        if field == "status" and op in ("==", "="):
            stmt = stmt.where(SchedulerIntakeItem.status == val)
        elif field == "source" and op in ("==", "="):
            stmt = stmt.where(SchedulerIntakeItem.source == val)
        elif field == "source_ref_id" and op in ("==", "="):
            stmt = stmt.where(SchedulerIntakeItem.source_ref_id == val)
    stmt = stmt.order_by(SchedulerIntakeItem.created_at.desc(), SchedulerIntakeItem.id.desc())
    if query._limit:
        stmt = stmt.limit(query._limit)
    rows = session.scalars(stmt).all()
    return [SqlSnapshot(row.id, intake_item_to_dict(row)) for row in rows]
