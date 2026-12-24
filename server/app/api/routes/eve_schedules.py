from fastapi import APIRouter, Depends, HTTPException, status
from app.db import get_db_client, SqlClient

from app.core.auth import get_current_user
from app.core.cache import CACHE_TTL_SHORT, cached
from app.core.errors import not_found
from app.repositories.eve_schedules import EveScheduleRepository
from app.schemas.eve_schedule import (
    EveScheduleCreate,
    EveScheduleListResponse,
    EveScheduleResponse,
    EveScheduleUpdate,
)
from app.services.eve.chat import EveChatError
from app.services.eve.schedule_runner import SCHEDULES_CACHE_PREFIX, forget_schedule_list, run_schedule

router = APIRouter(prefix="/eve/schedules")

@router.get("", response_model=EveScheduleListResponse)
@cached(ttl=CACHE_TTL_SHORT, prefix=SCHEDULES_CACHE_PREFIX)
def list_schedules(
    database: SqlClient = Depends(get_db_client),
    user: dict = Depends(get_current_user),
):
    repository = EveScheduleRepository(database, user["uid"])
    return {"schedules": repository.list()}


@router.post("", response_model=EveScheduleResponse, status_code=status.HTTP_201_CREATED)
def create_schedule(
    payload: EveScheduleCreate,
    database: SqlClient = Depends(get_db_client),
    user: dict = Depends(get_current_user),
):
    repository = EveScheduleRepository(database, user["uid"])
    result = repository.create(payload)
    forget_schedule_list(user["uid"])
    return result


@router.patch("/{schedule_id}", response_model=EveScheduleResponse)
def update_schedule(
    schedule_id: str,
    payload: EveScheduleUpdate,
    database: SqlClient = Depends(get_db_client),
    user: dict = Depends(get_current_user),
):
    repository = EveScheduleRepository(database, user["uid"])
    schedule = repository.update(schedule_id, payload)
    if not schedule:
        raise not_found("Schedule not found.")
    forget_schedule_list(user["uid"])
    return schedule


@router.delete("/{schedule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_schedule(
    schedule_id: str,
    database: SqlClient = Depends(get_db_client),
    user: dict = Depends(get_current_user),
):
    repository = EveScheduleRepository(database, user["uid"])
    if not repository.delete(schedule_id):
        raise not_found("Schedule not found.")
    forget_schedule_list(user["uid"])


@router.post("/{schedule_id}/run", response_model=EveScheduleResponse)
def run_schedule_now(
    schedule_id: str,
    database: SqlClient = Depends(get_db_client),
    user: dict = Depends(get_current_user),
):
    repository = EveScheduleRepository(database, user["uid"])
    schedule = repository.get(schedule_id)
    if not schedule:
        raise not_found("Schedule not found.")

    try:
        run_schedule(database, user, schedule)
    except EveChatError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error), headers=error.headers) from error
    updated = repository.mark_executed(schedule_id)
    forget_schedule_list(user["uid"])
    return updated or schedule
