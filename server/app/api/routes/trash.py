"""Routes for Trash / Recently Deleted records."""

from __future__ import annotations

import asyncio

from fastapi import APIRouter, Query, Response, status

from app.core.dependencies import CurrentUserId, DbClient
from app.core.errors import bad_request, not_found
from app.core.sync import broadcast_data_change
from app.schemas.trash import TrashEmptyResponse, TrashListResponse, TrashRestoreResponse
from app.services import trash as trash_service

router = APIRouter(prefix="/trash")


@router.get("", response_model=TrashListResponse)
async def list_trash(
    database: DbClient,
    user_id: CurrentUserId,
    kind: str | None = Query(default=None),
    q: str | None = Query(default=None, max_length=200),
    limit: int = Query(default=200, ge=1, le=500),
):
    try:
        return await asyncio.to_thread(
            trash_service.list_trash, database, user_id, kind=kind, query=q, limit=limit
        )
    except ValueError as err:
        raise bad_request(str(err)) from err


@router.post("/{kind}/{record_id}/restore", response_model=TrashRestoreResponse)
async def restore_trash_item(
    kind: str,
    record_id: str,
    database: DbClient,
    user_id: CurrentUserId,
):
    try:
        restored = await asyncio.to_thread(trash_service.restore_item, database, user_id, kind, record_id)
    except ValueError as err:
        raise bad_request(str(err)) from err
    if not restored:
        raise not_found("Deleted item not found.")
    await broadcast_data_change(user_id, kind, "restore", record_id)
    await broadcast_data_change(user_id, "trash", "restore", record_id)
    return TrashRestoreResponse(id=record_id, kind=kind, restored=True)


@router.delete("/{kind}/{record_id}", status_code=status.HTTP_204_NO_CONTENT)
async def purge_trash_item(
    kind: str,
    record_id: str,
    database: DbClient,
    user_id: CurrentUserId,
):
    try:
        purged = await asyncio.to_thread(trash_service.purge_item, database, user_id, kind, record_id)
    except ValueError as err:
        raise bad_request(str(err)) from err
    if not purged:
        raise not_found("Deleted item not found.")
    await broadcast_data_change(user_id, "trash", "purge", record_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("", response_model=TrashEmptyResponse)
async def empty_trash(
    database: DbClient,
    user_id: CurrentUserId,
    kind: str | None = Query(default=None),
):
    try:
        purged = await asyncio.to_thread(trash_service.empty_trash, database, user_id, kind=kind)
    except ValueError as err:
        raise bad_request(str(err)) from err
    if purged:
        await broadcast_data_change(user_id, "trash", "empty", kind or "all")
    return TrashEmptyResponse(purged=purged)
