"""Turning Gmail messages into todos, Eve schedules and proposals for the scheduler."""

import asyncio
from datetime import date

from fastapi import APIRouter, Depends, Query

from app.core.auth import get_current_user
from app.core.cache import cache_invalidate_prefix
from app.core.errors import bad_request
from app.core.sync import broadcast_data_change
from app.db import SqlClient, get_db_client
from app.repositories import todos as todos_repo
from app.repositories.eve_schedules import EveScheduleRepository
from app.schemas.eve_schedule import EveScheduleCreate
from app.schemas.gmail import ScheduleEveFromGmailRequest, ScheduleTodoFromGmailRequest
from app.schemas.todo import TodoCreate
from app.services.eve.schedule_runner import forget_schedule_list
from app.services.intake.sources_scan import scan_gmail_for_intake

router = APIRouter(prefix="/integrations/gmail")


@router.post("/schedule-todo", response_model=dict)
async def schedule_todo_from_gmail(
    payload: ScheduleTodoFromGmailRequest,
    database: SqlClient = Depends(get_db_client),
    user: dict = Depends(get_current_user),
):
    """Create a Todo or calendar-dated Todo from a Gmail message."""
    parsed_due: date | None = None
    if payload.due_date:
        try:
            parsed_due = date.fromisoformat(payload.due_date[:10])
        except ValueError as exc:
            raise bad_request("Invalid due_date format. Expected YYYY-MM-DD.") from exc
    elif payload.target == "calendar":
        parsed_due = date.today()

    title = (payload.title or payload.subject or "Gmail Task").strip()[:300]
    created_todo = await asyncio.to_thread(
        todos_repo.create_todo,
        database,
        user["uid"],
        TodoCreate(title=title, completed=False, due_date=parsed_due),
    )
    cache_invalidate_prefix(f"todos:{user['uid']}")
    cache_invalidate_prefix(f"workspace:overview:{user['uid']}")
    await broadcast_data_change(user["uid"], "todos", "create", created_todo.id)

    return {"todo": created_todo, "gmail_message_id": payload.gmail_message_id}


@router.post("/schedule-eve", response_model=dict)
async def schedule_eve_from_gmail(
    payload: ScheduleEveFromGmailRequest,
    database: SqlClient = Depends(get_db_client),
    user: dict = Depends(get_current_user),
):
    """Create an Eve schedule from a Gmail message."""
    title = (payload.title or payload.subject or "Gmail Follow-up").strip()[:120]
    prompt = (
        payload.prompt
        or f"Follow up on email from {payload.sender}: {payload.subject}\n\n{payload.snippet[:1000]}"
    ).strip()[:2000]

    schedule_repo = EveScheduleRepository(database, user["uid"])
    created_schedule = await asyncio.to_thread(
        schedule_repo.create,
        EveScheduleCreate(
            title=title,
            prompt=prompt,
            schedule_type=payload.schedule_type,
            action_type=payload.action_type,
            execute_at=payload.execute_at,
            cron_expression=payload.cron_expression,
            enabled=True,
        ),
    )
    forget_schedule_list(user["uid"])
    return {"schedule": created_schedule, "gmail_message_id": payload.gmail_message_id}


@router.post("/scan-schedule")
async def scan_gmail_schedule(
    account_id: str | None = Query(None),
    max_messages: int = Query(default=8, ge=1, le=20),
    database: SqlClient = Depends(get_db_client),
    user: dict = Depends(get_current_user),
):
    """Scan recent Gmail inbox messages into the AI Scheduler triage queue."""
    items = await scan_gmail_for_intake(
        database,
        user["uid"],
        account_id=account_id,
        max_messages=max_messages,
    )
    if items:
        await broadcast_data_change(user["uid"], "intake", "gmail_scan", None)
    return {"extracted": len(items), "items": items}
