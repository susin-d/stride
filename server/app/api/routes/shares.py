"""Multi-user sharing routes for projects, documents, and timetables."""

from __future__ import annotations

import asyncio
from typing import Literal

from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel, Field

from app.core.auth import get_current_user
from app.core.dependencies import CurrentUserId, DbClient
from app.core.errors import bad_request, not_found
from app.repositories import shares as shares_repo

router = APIRouter(prefix="/shares")


class ShareCreateRequest(BaseModel):
    resource_kind: Literal["projects", "documents", "timetable"]
    resource_id: str = Field(..., min_length=1, max_length=64)
    shared_with_email: str | None = Field(default=None, max_length=255)
    permission: Literal["view", "edit"] = "view"
    is_public: bool = False


@router.get("")
async def list_outgoing_shares(database: DbClient, user_id: CurrentUserId):
    items = await asyncio.to_thread(shares_repo.list_outgoing, database, user_id)
    return {"items": items}


@router.get("/incoming")
async def list_incoming_shares(database: DbClient, user: dict = Depends(get_current_user)):
    items = await asyncio.to_thread(
        shares_repo.list_incoming, database, user["uid"], user.get("email")
    )
    return {"items": items}


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_share(payload: ShareCreateRequest, database: DbClient, user_id: CurrentUserId):
    if not payload.is_public and not payload.shared_with_email:
        raise bad_request("Provide shared_with_email or enable is_public.")
    try:
        return await asyncio.to_thread(
            shares_repo.create_share,
            database,
            user_id,
            resource_kind=payload.resource_kind,
            resource_id=payload.resource_id,
            shared_with_email=payload.shared_with_email,
            permission=payload.permission,
            is_public=payload.is_public,
        )
    except LookupError as err:
        raise not_found(str(err)) from err
    except ValueError as err:
        raise bad_request(str(err)) from err


@router.delete("/{share_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_share(share_id: str, database: DbClient, user_id: CurrentUserId):
    if not await asyncio.to_thread(shares_repo.revoke_share, database, user_id, share_id):
        raise not_found("Share not found.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/public/{token}")
async def get_public_share(token: str, database: DbClient):
    data = await asyncio.to_thread(shares_repo.read_public_share, database, token)
    if data is None:
        raise not_found("Shared resource not found.")
    return data
