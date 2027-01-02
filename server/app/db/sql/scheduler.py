"""Timetable blocks."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import and_, or_, select, update
from sqlalchemy.orm import Session

from app.db.sql.table import Table
from app.db.sql.values import iso
from app.models import TimetableBlock


def timetable_block_to_dict(b: TimetableBlock) -> dict[str, Any]:
    """Serialize TimetableBlock model to dictionary."""
    return {
        "id": b.id,
        "title": b.title,
        "description": b.description or "",
        "block_type": b.block_type,
        "start_at": iso(b.start_at) or "",
        "end_at": iso(b.end_at) or "",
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


TIMETABLE_BLOCKS = Table(
    TimetableBlock,
    timetable_block_to_dict,
    writable=frozenset(
        {
            "title", "description", "block_type", "start_at", "end_at", "all_day", "recurrence_rule",
            "todo_id", "source", "source_ref_id", "external_calendar_id", "external_event_id", "locked",
            "status", "block_metadata",
        }
    ),
    aliases={"metadata": "block_metadata"},
)


def _to_utc(moment: datetime) -> datetime:
    return moment.astimezone(timezone.utc) if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def list_blocks_in_window(
    session: Session,
    user_id: str,
    start_at: datetime | None = None,
    end_at: datetime | None = None,
) -> list[dict[str, Any]]:
    """Return non-deleted blocks overlapping [start_at, end_at) plus all recurring blocks."""
    statement = select(TimetableBlock).where(
        TimetableBlock.user_id == user_id,
        TimetableBlock.deleted.is_(False),
    )
    if start_at is not None or end_at is not None:
        overlap_parts = []
        if end_at is not None:
            overlap_parts.append(TimetableBlock.start_at < _to_utc(end_at))
        if start_at is not None:
            overlap_parts.append(TimetableBlock.end_at > _to_utc(start_at))
        statement = statement.where(
            or_(
                and_(TimetableBlock.recurrence_rule.is_not(None), TimetableBlock.recurrence_rule != ""),
                and_(*overlap_parts),
            )
        )
    statement = statement.order_by(TimetableBlock.start_at.asc(), TimetableBlock.id.asc())
    return [timetable_block_to_dict(row) for row in session.scalars(statement)]


def restore_blocks_of_task(session: Session, user_id: str, todo_id: str, deleted_since: datetime) -> int:
    """Bring back a task's blocks that were deleted at or after a time; returns how many."""
    statement = (
        update(TimetableBlock)
        .where(
            TimetableBlock.user_id == user_id,
            TimetableBlock.todo_id == todo_id,
            TimetableBlock.deleted.is_(True),
            TimetableBlock.deleted_at >= deleted_since,
        )
        .values(deleted=False, deleted_at=None)
        .execution_options(synchronize_session=False)
    )
    return session.execute(statement).rowcount
