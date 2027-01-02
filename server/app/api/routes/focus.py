"""Focus / Pomodoro timer and actual-time tracking routes."""

from __future__ import annotations

import asyncio

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from app.core.dependencies import CurrentUserId, DbClient
from app.core.errors import not_found
from app.repositories import focus as focus_repo
from app.services.workspace_cache import forget_cached_records

router = APIRouter(prefix="/focus")


class FocusStartRequest(BaseModel):
    title: str = Field(default="Focus session", min_length=1, max_length=255)
    planned_minutes: int = Field(default=25, ge=1, le=240)
    todo_id: str | None = Field(default=None, max_length=64)
    block_id: str | None = Field(default=None, max_length=64)


class FocusCompleteRequest(BaseModel):
    actual_minutes: int | None = Field(default=None, ge=1, le=720)
    notes: str = Field(default="", max_length=2000)


@router.post("/start", status_code=201)
async def start_focus_session(payload: FocusStartRequest, database: DbClient, user_id: CurrentUserId):
    return await asyncio.to_thread(
        focus_repo.start_session,
        database,
        user_id,
        title=payload.title,
        planned_minutes=payload.planned_minutes,
        todo_id=payload.todo_id,
        block_id=payload.block_id,
    )


@router.post("/{session_id}/complete")
async def complete_focus_session(
    session_id: str,
    payload: FocusCompleteRequest,
    database: DbClient,
    user_id: CurrentUserId,
):
    completed = await asyncio.to_thread(
        focus_repo.complete_session,
        database,
        user_id,
        session_id,
        actual_minutes=payload.actual_minutes,
        notes=payload.notes,
    )
    if completed is None:
        raise not_found("Focus session not found.")
    if completed.get("todo_id"):
        forget_cached_records(user_id, "todos")
    return completed


@router.get("/sessions")
async def list_focus_sessions(
    database: DbClient,
    user_id: CurrentUserId,
    limit: int = Query(default=50, ge=1, le=200),
):
    items = await asyncio.to_thread(focus_repo.list_sessions, database, user_id, limit)
    return {"items": items}


@router.get("/stats")
async def get_focus_stats(database: DbClient, user_id: CurrentUserId):
    return await asyncio.to_thread(focus_repo.focus_stats, database, user_id)
