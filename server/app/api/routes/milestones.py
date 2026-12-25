import asyncio

from fastapi import APIRouter, Query, Response, status

from app.core.cache import CACHE_TTL_SHORT, cached
from app.core.dependencies import CurrentUserId, DbClient
from app.core.errors import not_found
from app.core.sync import broadcast_data_change
from app.repositories import milestones
from app.schemas.milestone import MilestoneCreate, MilestoneResponse, MilestoneUpdate
from app.schemas.workspace import PageResponse
from app.services.workspace_cache import forget_cached_records

router = APIRouter(prefix="/milestones")

_CACHE_PREFIX = "milestones"
_NOT_FOUND = "Milestone not found."


async def _publish_change(user_id: str, action: str, milestone_id: str) -> None:
    forget_cached_records(user_id, "milestones")
    await broadcast_data_change(user_id, _CACHE_PREFIX, action, milestone_id)


@router.get("", response_model=PageResponse)
@cached(ttl=CACHE_TTL_SHORT, prefix=_CACHE_PREFIX)
async def list_milestones(
    database: DbClient,
    user_id: CurrentUserId,
    cursor: str | None = None,
    limit: int = Query(default=50, ge=1, le=50),
):
    items, next_cursor, has_more = await asyncio.to_thread(
        milestones.list_milestones_page, database, user_id, cursor, limit
    )
    return {"items": items, "next_cursor": next_cursor, "has_more": has_more}


@router.post("", response_model=MilestoneResponse, status_code=status.HTTP_201_CREATED)
async def create_milestone(milestone: MilestoneCreate, database: DbClient, user_id: CurrentUserId):
    created = await asyncio.to_thread(milestones.create_milestone, database, user_id, milestone)
    await _publish_change(user_id, "create", created.id)
    return created


@router.patch("/{milestone_id}", response_model=MilestoneResponse)
async def update_milestone(
    milestone_id: str, changes: MilestoneUpdate, database: DbClient, user_id: CurrentUserId
):
    updated = await asyncio.to_thread(milestones.update_milestone, database, user_id, milestone_id, changes)
    if updated is None:
        raise not_found(_NOT_FOUND)
    await _publish_change(user_id, "update", milestone_id)
    return updated


@router.delete("/{milestone_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_milestone(milestone_id: str, database: DbClient, user_id: CurrentUserId):
    if not await asyncio.to_thread(milestones.delete_milestone, database, user_id, milestone_id):
        raise not_found(_NOT_FOUND)
    await _publish_change(user_id, "delete", milestone_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{milestone_id}/restore", response_model=MilestoneResponse)
async def restore_milestone(milestone_id: str, database: DbClient, user_id: CurrentUserId):
    restored = await asyncio.to_thread(milestones.restore_milestone, database, user_id, milestone_id)
    if restored is None:
        raise not_found(_NOT_FOUND)
    await _publish_change(user_id, "restore", milestone_id)
    return restored
