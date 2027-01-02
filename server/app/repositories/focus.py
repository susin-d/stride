"""Repository for Focus / Pomodoro sessions and actual-time calibration."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.db import SqlClient
from app.db.sql.focus import FOCUS_SESSIONS
from app.db.sql.todos import TODOS
from app.db.sql.values import utc_now
from app.repositories.user_rows import UserRows


def start_session(
    database: SqlClient,
    user_id: str,
    *,
    title: str = "Focus session",
    planned_minutes: int = 25,
    todo_id: str | None = None,
    block_id: str | None = None,
) -> dict[str, Any]:
    return UserRows(database, FOCUS_SESSIONS, user_id).create(
        {
            "title": title,
            "planned_minutes": planned_minutes,
            "todo_id": todo_id,
            "block_id": block_id,
            "started_at": utc_now(),
            "completed": False,
            "actual_minutes": 0,
        }
    )


def complete_session(
    database: SqlClient,
    user_id: str,
    session_id: str,
    *,
    actual_minutes: int | None = None,
    notes: str = "",
) -> dict[str, Any] | None:
    rows = UserRows(database, FOCUS_SESSIONS, user_id)
    existing = rows.get(session_id)
    if existing is None:
        return None
    now = utc_now()
    if actual_minutes is None:
        started_raw = existing.get("started_at")
        if started_raw:
            started = datetime.fromisoformat(started_raw)
            if started.tzinfo is None:
                started = started.replace(tzinfo=timezone.utc)
            elapsed = max(1, int(round((now - started).total_seconds() / 60)))
        else:
            elapsed = int(existing.get("planned_minutes") or 25)
        actual_minutes = elapsed

    updated = rows.update(
        session_id,
        {
            "actual_minutes": actual_minutes,
            "ended_at": now,
            "completed": True,
            "notes": notes,
        },
    )
    if updated and updated.get("todo_id"):
        todo_rows = UserRows(database, TODOS, user_id)
        todo = todo_rows.get(updated["todo_id"])
        if todo:
            prev = int(todo.get("actual_minutes") or 0)
            todo_rows.update(updated["todo_id"], {"actual_minutes": prev + actual_minutes})
    return updated


def list_sessions(database: SqlClient, user_id: str, limit: int = 50) -> list[dict[str, Any]]:
    return UserRows(database, FOCUS_SESSIONS, user_id).list(order_by="started_at", descending=True, limit=limit)


def focus_stats(database: SqlClient, user_id: str) -> dict[str, Any]:
    sessions = list_sessions(database, user_id, limit=200)
    completed = [s for s in sessions if s.get("completed")]
    total_planned = sum(int(s.get("planned_minutes") or 0) for s in completed)
    total_actual = sum(int(s.get("actual_minutes") or 0) for s in completed)
    calibration_ratio = round(total_actual / total_planned, 2) if total_planned > 0 else 1.0
    return {
        "completed_sessions": len(completed),
        "total_planned_minutes": total_planned,
        "total_actual_minutes": total_actual,
        "calibration_ratio": calibration_ratio,
    }
