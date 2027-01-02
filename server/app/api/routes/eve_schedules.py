import asyncio

from fastapi import APIRouter, Depends, HTTPException, status
from app.db import SqlClient
from app.core.dependencies import resolve_db_client

from app.core.auth import get_current_user
from app.core.cache import CACHE_TTL_SHORT, cached
from app.core.errors import not_found, unprocessable
from app.core.threads import run_slow
from app.repositories.eve_schedules import EveScheduleRepository
from app.schemas.eve_schedule import (
    EveScheduleCreate,
    EveScheduleListResponse,
    EveScheduleResponse,
    EveScheduleUpdate,
)
from app.services import eve_schedules as schedules_service
from app.services.eve.chat import EveChatError
from app.services.eve.schedule_runner import run_schedule
from app.services.workspace_cache import forget_cached_records

router = APIRouter(prefix="/eve/schedules")


@router.get("", response_model=EveScheduleListResponse)
@cached(ttl=CACHE_TTL_SHORT, prefix="eve:schedules")
async def list_schedules(
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    repository = EveScheduleRepository(database, user["uid"])
    return {"schedules": await asyncio.to_thread(repository.list)}


@router.post("", response_model=EveScheduleResponse, status_code=status.HTTP_201_CREATED)
async def create_schedule(
    payload: EveScheduleCreate,
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    try:
        return await asyncio.to_thread(schedules_service.create_schedule, database, user["uid"], payload)
    except ValueError as error:
        raise unprocessable(str(error)) from error


@router.patch("/{schedule_id}", response_model=EveScheduleResponse)
async def update_schedule(
    schedule_id: str,
    payload: EveScheduleUpdate,
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    try:
        schedule = await asyncio.to_thread(schedules_service.update_schedule, database, user["uid"], schedule_id, payload)
    except ValueError as error:
        raise unprocessable(str(error)) from error
    if not schedule:
        raise not_found("Schedule not found.")
    return schedule


@router.delete("/{schedule_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_schedule(
    schedule_id: str,
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    repository = EveScheduleRepository(database, user["uid"])
    if not await asyncio.to_thread(repository.delete, schedule_id):
        raise not_found("Schedule not found.")
    forget_cached_records(user["uid"], "eve_schedules")


@router.post("/{schedule_id}/run", response_model=EveScheduleResponse)
async def run_schedule_now(
    schedule_id: str,
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    repository = EveScheduleRepository(database, user["uid"])
    schedule = await asyncio.to_thread(repository.get, schedule_id)
    if not schedule:
        raise not_found("Schedule not found.")

    try:
        await run_slow(run_schedule, database, user, schedule)
    except EveChatError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error), headers=error.headers) from error
    updated = await asyncio.to_thread(schedules_service.mark_executed, database, user["uid"], schedule_id)
    return updated or schedule
