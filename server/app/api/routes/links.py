import asyncio

from fastapi import APIRouter, Query, Response, status

from app.core.dependencies import CurrentUserId, DbClient
from app.core.errors import not_found
from app.core.sync import broadcast_data_change
from app.schemas.record_link import LinkableKind, LinkedRecord, RecordLinkCreate, RecordRef, RecordSummary
from app.services import links

router = APIRouter(prefix="/links")

_ENTITY = "links"


@router.get("", response_model=list[LinkedRecord])
async def list_linked_records(
    kind: LinkableKind,
    database: DbClient,
    user_id: CurrentUserId,
    record_id: str = Query(min_length=1, max_length=64),
):
    linked = await asyncio.to_thread(
        links.list_linked_records, database, user_id, RecordRef(kind=kind, id=record_id)
    )
    if linked is None:
        raise not_found("Record not found.")
    return linked


@router.get("/search", response_model=list[RecordSummary])
async def search_linkable_records(
    database: DbClient,
    user_id: CurrentUserId,
    q: str = Query(default="", max_length=200),
    kind: LinkableKind | None = None,
):
    return await asyncio.to_thread(
        links.search_linkable_records, database, user_id, q, [kind] if kind else None
    )


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_link(link: RecordLinkCreate, database: DbClient, user_id: CurrentUserId) -> dict[str, str]:
    link_id = await asyncio.to_thread(links.link_records, database, user_id, link.first, link.second)
    if link_id is None:
        raise not_found("Record not found.")
    await broadcast_data_change(user_id, _ENTITY, "create", link_id)
    return {"id": link_id}


@router.delete("/{link_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_link(link_id: str, database: DbClient, user_id: CurrentUserId):
    if not await asyncio.to_thread(links.unlink, database, user_id, link_id):
        raise not_found("Link not found.")
    await broadcast_data_change(user_id, _ENTITY, "delete", link_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
