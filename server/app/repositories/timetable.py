"""Timetable & scheduler preferences repository — pure data access."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.core.rls import set_rls_user
from app.db import SqlClient
from app.db.sql import scheduler as scheduler_sql
from app.db.sql.scheduler import TIMETABLE_BLOCKS
from app.repositories.settings import load_setting, save_setting
from app.repositories.user_rows import UserRows
from app.schemas.scheduler import SchedulerPreferences, TimetableBlockCreate, TimetableBlockUpdate

_PREFERENCES_SETTING = "scheduler"
PLANNER_SOURCE = "ai_planner"
TITLE_LENGTH = 255


def _rows(database: SqlClient, user_id: str) -> UserRows:
    return UserRows(database, TIMETABLE_BLOCKS, user_id)


def _as_utc(text: str) -> datetime:
    moment = datetime.fromisoformat(text)
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def _overlaps(block: dict[str, Any], start_at: datetime | None, end_at: datetime | None) -> bool:
    # Recurring blocks are always kept; the service expands them into the period.
    if block["recurrence_rule"]:
        return True
    if end_at and _as_utc(block["start_at"]) >= end_at:
        return False
    return not (start_at and _as_utc(block["end_at"]) <= start_at)


def list_blocks(
    database: SqlClient,
    user_id: str,
    start_at: datetime | None = None,
    end_at: datetime | None = None,
) -> list[dict[str, Any]]:
    blocks = _rows(database, user_id).list(order_by="start_at", descending=False)
    return [block for block in blocks if _overlaps(block, start_at, end_at)]


def list_task_blocks(database: SqlClient, user_id: str, todo_id: str) -> list[dict[str, Any]]:
    """The blocks of one task, earliest first."""
    return _rows(database, user_id).list(order_by="start_at", descending=False, todo_id=todo_id)


def restore_task_blocks(database: SqlClient, user_id: str, todo_id: str, deleted_since: datetime) -> int:
    with database.transaction() as session:
        set_rls_user(session, user_id)
        return scheduler_sql.restore_blocks_of_task(session, user_id, todo_id, deleted_since)


def get_block(database: SqlClient, user_id: str, block_id: str) -> dict[str, Any] | None:
    return _rows(database, user_id).get(block_id)


def create_block(database: SqlClient, user_id: str, payload: TimetableBlockCreate) -> dict[str, Any]:
    return _rows(database, user_id).create(payload.model_dump())


def update_block(
    database: SqlClient,
    user_id: str,
    block_id: str,
    changes: TimetableBlockUpdate,
) -> dict[str, Any] | None:
    return _rows(database, user_id).update(block_id, changes.model_dump(exclude_unset=True))


def delete_block(database: SqlClient, user_id: str, block_id: str) -> bool:
    return _rows(database, user_id).soft_delete(block_id)


def restore_block(database: SqlClient, user_id: str, block_id: str) -> bool:
    return _rows(database, user_id).restore(block_id)


def get_preferences(database: SqlClient, user_id: str) -> SchedulerPreferences:
    try:
        return SchedulerPreferences(**(load_setting(database, user_id, _PREFERENCES_SETTING) or {}))
    except ValueError:
        return SchedulerPreferences()


def save_preferences(database: SqlClient, user_id: str, prefs: SchedulerPreferences) -> SchedulerPreferences:
    save_setting(database, user_id, _PREFERENCES_SETTING, prefs.model_dump())
    return prefs
