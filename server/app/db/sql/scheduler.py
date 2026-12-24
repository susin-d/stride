"""Timetable blocks."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import update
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
