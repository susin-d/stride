"""AI Timetable & Task Scheduler HTTP routes."""

import asyncio
from datetime import datetime

from fastapi import APIRouter, Depends, Query, Response, status

from app.core.auth import get_current_user
from app.core.cache import CACHE_TTL_LONG, cache_invalidate_prefix, cached
from app.core.errors import not_found
from app.core.sync import broadcast_data_change
from app.db import SqlClient
from app.core.dependencies import resolve_db_client
from app.repositories import timetable as timetable_repo
from app.schemas.scheduler import (
    AutoPlanRequest,
    AutoPlanResponse,
    SchedulerPreferences,
    TimetableBlockCreate,
    TimetableBlockResponse,
    TimetableBlockUpdate,
)
from app.services.scheduler import (
    create_block,
    delete_block,
    get_scheduler_overview,
    plan_schedule,
    rebalance_schedule,
    save_preferences,
    update_block,
)

router = APIRouter(prefix="/scheduler")


def _invalidate_scheduler(user_id: str) -> None:
    cache_invalidate_prefix(f"todos:{user_id}")
    cache_invalidate_prefix(f"scheduler:overview:{user_id}")
    cache_invalidate_prefix(f"scheduler:blocks:{user_id}")
    cache_invalidate_prefix(f"workspace:overview:{user_id}")


@router.get("/overview")
@cached(ttl=15, prefix="scheduler:overview")
async def scheduler_overview(
    start: str | None = Query(default=None),
    end: str | None = Query(default=None),
    include_intake: bool = Query(default=False),
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    return await asyncio.to_thread(get_scheduler_overview, database, user["uid"], start, end, include_intake)


@router.get("/blocks", response_model=list[TimetableBlockResponse])
@cached(ttl=15, prefix="scheduler:blocks")
async def list_timetable_blocks(
    start: datetime | None = Query(default=None),
    end: datetime | None = Query(default=None),
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    return await asyncio.to_thread(timetable_repo.list_blocks, database, user["uid"], start, end)


@router.post("/blocks", response_model=TimetableBlockResponse, status_code=status.HTTP_201_CREATED)
async def create_timetable_block(
    payload: TimetableBlockCreate,
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    created = await asyncio.to_thread(create_block, database, user["uid"], payload)
    _invalidate_scheduler(user["uid"])
    await broadcast_data_change(user["uid"], "timetable", "create", created["id"])
    return created


@router.patch("/blocks/{block_id}", response_model=TimetableBlockResponse)
async def update_timetable_block(
    block_id: str,
    changes: TimetableBlockUpdate,
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    updated = await asyncio.to_thread(update_block, database, user["uid"], block_id, changes)
    if updated is None:
        raise not_found("Timetable block not found.")
    _invalidate_scheduler(user["uid"])
    await broadcast_data_change(user["uid"], "timetable", "update", block_id)
    return updated


@router.delete("/blocks/{block_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_timetable_block(
    block_id: str,
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    ok = await asyncio.to_thread(delete_block, database, user["uid"], block_id)
    if not ok:
        raise not_found("Timetable block not found.")
    _invalidate_scheduler(user["uid"])
    await broadcast_data_change(user["uid"], "timetable", "delete", block_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/plan", response_model=AutoPlanResponse)
async def auto_plan_schedule(
    payload: AutoPlanRequest,
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    result = await asyncio.to_thread(plan_schedule, database, user["uid"], payload)
    if not payload.dry_run and result.planned:
        _invalidate_scheduler(user["uid"])
        await broadcast_data_change(user["uid"], "timetable", "plan", None)
    return result


@router.post("/rebalance", response_model=AutoPlanResponse)
async def rebalance_user_schedule(
    days: int = Query(default=7, ge=1, le=14),
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    result = await asyncio.to_thread(rebalance_schedule, database, user["uid"], days)
    _invalidate_scheduler(user["uid"])
    await broadcast_data_change(user["uid"], "timetable", "rebalance", None)
    return result


@router.get("/preferences", response_model=SchedulerPreferences)
@cached(ttl=CACHE_TTL_LONG, prefix="scheduler:preferences")
async def get_scheduler_preferences(
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    return await asyncio.to_thread(timetable_repo.get_preferences, database, user["uid"])


@router.put("/preferences", response_model=SchedulerPreferences)
async def update_scheduler_preferences(
    prefs: SchedulerPreferences,
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    saved = await asyncio.to_thread(save_preferences, database, user["uid"], prefs)
    await broadcast_data_change(user["uid"], "scheduler_preferences", "update", None)
    return saved


@router.post("/blocks/{block_id}/sync-google")
async def push_block_to_google_calendar(
    block_id: str,
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    """Push a Stride timetable block to the user's primary Google Calendar (opt-in two-way sync)."""
    from app.core.errors import bad_request
    from app.repositories.integration_accounts import IntegrationAccounts
    from app.services.google_calendar import create_google_calendar_event
    from app.services.oauth import decrypt_google_token, refresh_google_token

    block = await asyncio.to_thread(timetable_repo.get_block, database, user["uid"], block_id)
    if not block:
        raise not_found("Timetable block not found.")

    account = await asyncio.to_thread(IntegrationAccounts(database, user["uid"], "google_calendar").get_or_first)
    if account is None:
        raise bad_request("No Google Calendar account connected.")
    if not account.get("write_enabled"):
        raise bad_request("Google Calendar is in read-only mode. Re-authorize with two-way sync enabled.")

    access_token = await refresh_google_token(decrypt_google_token(account["refresh_token"]))
    created = await create_google_calendar_event(
        access_token,
        title=block["title"],
        description=block.get("description") or "",
        start_at=block["start_at"],
        end_at=block["end_at"],
    )
    return {"synced": True, "google_event_id": created.get("id"), "html_link": created.get("htmlLink")}
