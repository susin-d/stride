"""SQL handlers for 'users/{user_id}/timetable_blocks' (and calendar_events alias)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.sql._shared import coerce_model_value
from app.db.sql.query import SqlSnapshot
from app.models import TimetableBlock

if TYPE_CHECKING:
    from app.db.sql.query import SqlQuery


def timetable_block_to_dict(b: TimetableBlock) -> dict[str, Any]:
    """Serialize TimetableBlock model to dictionary."""
    return {
        "id": b.id,
        "title": b.title,
        "description": b.description or "",
        "block_type": b.block_type,
        "start_at": b.start_at.isoformat() if b.start_at else "",
        "end_at": b.end_at.isoformat() if b.end_at else "",
        "all_day": bool(b.all_day),
        "recurrence_rule": b.recurrence_rule,
        "todo_id": b.todo_id,
        "source": b.source,
        "source_ref_id": b.source_ref_id,
        "external_calendar_id": b.external_calendar_id,
        "external_event_id": b.external_event_id,
        "locked": bool(b.locked),
        "status": b.status,
        "metadata": b.block_metadata if isinstance(b.block_metadata, dict) else {},
        "deleted": bool(b.deleted),
        "deleted_at": b.deleted_at.isoformat() if b.deleted_at else None,
        "created_at": b.created_at.isoformat() if b.created_at else "",
        "updated_at": b.updated_at.isoformat() if b.updated_at else "",
    }


def _coerce_block_dt(value: Any, fallback: datetime | None = None) -> datetime:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, str) and value.strip():
        raw = value.strip()
        if len(raw) == 10:
            raw = f"{raw}T09:00:00+00:00"
        return coerce_model_value("start_at", raw)
    return fallback or datetime.now(timezone.utc)


def get_timetable_block_doc(session: Session, user_id: str, doc_id: str) -> SqlSnapshot:
    block = session.get(TimetableBlock, doc_id)
    if not block or block.user_id != user_id:
        return SqlSnapshot(doc_id, None, exists=False)
    return SqlSnapshot(doc_id, timetable_block_to_dict(block))


def set_timetable_block_doc(
    session: Session,
    user_id: str,
    doc_id: str,
    data: dict[str, Any],
    merge: bool = False,
) -> None:
    block = session.get(TimetableBlock, doc_id)
    # Compatibility: allow calendar_events style {date, time, notes}
    start_raw = data.get("start_at")
    if not start_raw and data.get("date"):
        t = (data.get("time") or "09:00").strip()
        start_raw = f"{data['date']}T{t}:00+00:00" if len(t) == 5 else f"{data['date']}T09:00:00+00:00"
    end_raw = data.get("end_at")
    if not end_raw and start_raw:
        start_dt = _coerce_block_dt(start_raw)
        end_raw = datetime.fromtimestamp(start_dt.timestamp() + 3600, tz=timezone.utc)

    if not block:
        start_dt = _coerce_block_dt(start_raw)
        end_dt = _coerce_block_dt(end_raw, start_dt)
        block = TimetableBlock(
            id=doc_id,
            user_id=user_id,
            title=data.get("title", ""),
            description=data.get("description") or data.get("notes") or "",
            block_type=data.get("block_type", "event") or "event",
            start_at=start_dt,
            end_at=end_dt,
            all_day=bool(data.get("all_day", False)),
            recurrence_rule=data.get("recurrence_rule"),
            todo_id=data.get("todo_id"),
            source=data.get("source", "manual") or "manual",
            source_ref_id=data.get("source_ref_id"),
            external_calendar_id=data.get("external_calendar_id"),
            external_event_id=data.get("external_event_id"),
            locked=bool(data.get("locked", False)),
            status=data.get("status", "scheduled") or "scheduled",
            block_metadata=data.get("metadata") if isinstance(data.get("metadata"), dict) else {},
        )
        session.add(block)
    else:
        if block.user_id != user_id:
            raise PermissionError("Not owner")
        _ALLOWED = {
            "title",
            "description",
            "block_type",
            "start_at",
            "end_at",
            "all_day",
            "recurrence_rule",
            "todo_id",
            "source",
            "source_ref_id",
            "external_calendar_id",
            "external_event_id",
            "locked",
            "status",
            "deleted",
            "deleted_at",
        }
        for k, val in data.items():
            if k == "metadata" and isinstance(val, dict):
                block.block_metadata = val
            elif k in ("start_at", "end_at"):
                setattr(block, k, _coerce_block_dt(val))
            elif k in _ALLOWED and hasattr(block, k):
                setattr(block, k, coerce_model_value(k, val))
    session.commit()


def delete_timetable_block_doc(session: Session, doc_id: str, user_id: str | None = None) -> None:
    block = session.get(TimetableBlock, doc_id)
    if not block:
        return
    if user_id is not None and block.user_id != user_id:
        return
    session.delete(block)
    session.commit()


def query_timetable_blocks(session: Session, user_id: str, query: SqlQuery) -> list[SqlSnapshot]:
    stmt = select(TimetableBlock).where(TimetableBlock.user_id == user_id)
    has_deleted_filter = any(f[0] == "deleted" for f in query.filters)
    if not has_deleted_filter:
        stmt = stmt.where(TimetableBlock.deleted == False)  # noqa: E712
    for field, op, val in query.filters:
        if field == "deleted" and op in ("==", "="):
            stmt = stmt.where(TimetableBlock.deleted == val) if val else stmt.where(TimetableBlock.deleted == False)  # noqa: E712
        elif field == "todo_id" and op in ("==", "="):
            stmt = stmt.where(TimetableBlock.todo_id == val)
    stmt = stmt.order_by(TimetableBlock.start_at.asc(), TimetableBlock.id.asc())
    if query._limit:
        stmt = stmt.limit(query._limit)
    rows = session.scalars(stmt).all()
    return [SqlSnapshot(row.id, timetable_block_to_dict(row)) for row in rows]
