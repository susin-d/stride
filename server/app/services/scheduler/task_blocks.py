"""Keeps tasks and their timetable blocks in step: every change to one is carried over to the other."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.db import SqlClient
from app.repositories import timetable as timetable_repo
from app.repositories import todos as todos_repo
from app.schemas.scheduler import TimetableBlockCreate, TimetableBlockUpdate
from app.schemas.todo import TodoResponse, TodoUpdate
from app.services.scheduler.conflicts import parse_dt


def is_over(block: dict[str, Any], now: datetime) -> bool:
    end = parse_dt(block["end_at"])
    return not block["recurrence_rule"] and end is not None and end <= now


def refresh_task_times(database: SqlClient, user_id: str, todo_id: str | None) -> None:
    """Show the task's next block as its scheduled time, or its last one; without blocks it is unscheduled."""
    if not todo_id:
        return
    now = datetime.now(timezone.utc)
    blocks = [b for b in timetable_repo.list_task_blocks(database, user_id, todo_id) if b["status"] != "skipped"]
    block = next((b for b in blocks if not is_over(b, now)), blocks[-1] if blocks else None)
    times = TodoUpdate(
        scheduled_start=parse_dt(block["start_at"]) if block else None,
        scheduled_end=parse_dt(block["end_at"]) if block else None,
        auto_scheduled=bool(block) and block["source"] == timetable_repo.PLANNER_SOURCE,
    )
    todos_repo.update_todo(database, user_id, todo_id, times)


def create_block(database: SqlClient, user_id: str, payload: TimetableBlockCreate) -> dict[str, Any]:
    with database.batch_transaction(user_id):
        created = timetable_repo.create_block(database, user_id, payload)
        refresh_task_times(database, user_id, payload.todo_id)
        return created


def update_block(
    database: SqlClient, user_id: str, block_id: str, changes: TimetableBlockUpdate
) -> dict[str, Any] | None:
    with database.batch_transaction(user_id):
        before = timetable_repo.get_block(database, user_id, block_id)
        if before is None:
            return None
        updated = timetable_repo.update_block(database, user_id, block_id, changes)
        if updated is None:
            return None
        for todo_id in {before["todo_id"], updated["todo_id"]}:
            refresh_task_times(database, user_id, todo_id)
        return updated


def delete_block(database: SqlClient, user_id: str, block_id: str) -> bool:
    with database.batch_transaction(user_id):
        block = timetable_repo.get_block(database, user_id, block_id)
        if block is None:
            return False
        timetable_repo.delete_block(database, user_id, block_id)
        refresh_task_times(database, user_id, block["todo_id"])
        return True


def update_task(database: SqlClient, user_id: str, todo_id: str, changes: TodoUpdate) -> TodoResponse | None:
    """Change a task; its blocks follow when it is finished, reopened or renamed."""
    with database.batch_transaction(user_id):
        before = todos_repo.get_todo(database, user_id, todo_id)
        if before is None:
            return None
        after = todos_repo.update_todo(database, user_id, todo_id, changes)
        if after is None:
            return None
        finished_changed = after.completed != before.completed
        if not finished_changed and after.title == before.title:
            return after

        replaced_status, status = ("scheduled", "completed") if after.completed else ("completed", "scheduled")
        for block in timetable_repo.list_task_blocks(database, user_id, todo_id):
            values: dict[str, Any] = {}
            if finished_changed and block["status"] == replaced_status:
                values["status"] = status
            if after.title != before.title and block["title"] == before.title[: timetable_repo.TITLE_LENGTH]:
                values["title"] = after.title[: timetable_repo.TITLE_LENGTH]
            if values:
                timetable_repo.update_block(database, user_id, block["id"], TimetableBlockUpdate(**values))
        return after


def delete_task(database: SqlClient, user_id: str, todo_id: str) -> bool:
    with database.batch_transaction(user_id):
        if not todos_repo.delete_todo(database, user_id, todo_id):
            return False
        # The task goes first: its blocks are then the ones deleted after it, which is how restoring finds them.
        for block in timetable_repo.list_task_blocks(database, user_id, todo_id):
            timetable_repo.delete_block(database, user_id, block["id"])
        return True


def restore_task(database: SqlClient, user_id: str, todo_id: str) -> bool:
    """Bring back a task together with the blocks that were deleted with it."""
    with database.batch_transaction(user_id):
        deleted_at = todos_repo.deleted_at(database, user_id, todo_id)
        if not todos_repo.restore_todo(database, user_id, todo_id):
            return False
        if deleted_at:
            timetable_repo.restore_task_blocks(database, user_id, todo_id, deleted_at)
            refresh_task_times(database, user_id, todo_id)
        return True


def restore_and_get_task(database: SqlClient, user_id: str, todo_id: str) -> TodoResponse | None:
    """Restore a task plus its blocks and return the refreshed task in one transaction."""
    with database.batch_transaction(user_id):
        if not restore_task(database, user_id, todo_id):
            return None
        return todos_repo.get_todo(database, user_id, todo_id)
