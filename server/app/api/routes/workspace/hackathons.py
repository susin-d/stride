"""Hackathon routes: sources settings, list, create, update, and delete."""

import asyncio

from fastapi import APIRouter, Depends, Query, Response
from app.db import get_db_client, SqlClient

from app.api.routes.workspace._shared import (
    DEFAULT_PAGE_SIZE,
    MAX_PAGE_SIZE,
    invalidate_workspace_overview,
)
from app.core.auth import get_current_user
from app.core.cache import CACHE_TTL_LONG, cache_invalidate_prefix, snapshot_read
from app.core.errors import not_found
from app.core.pagination import decode_cursor, encode_cursor
from app.repositories.hackathons import HackathonRepository, enabled_sources, save_enabled_sources
from app.schemas.workspace import (
    HackathonCreate,
    HackathonResponse,
    HackathonUpdate,
    PageResponse,
)
from app.services.hackathon_sources import (
    SOURCE_CATALOG,
    SOURCE_IDS,
    fetch_enabled_hackathons,
)

router = APIRouter()


def _invalidate_hackathon_snapshots(user_id: str) -> None:
    cache_invalidate_prefix(f"hackathons:list:{user_id}")
    invalidate_workspace_overview(user_id)


@router.get("/hackathon-sources")
async def list_hackathon_sources(
    database: SqlClient = Depends(get_db_client),
    user: dict = Depends(get_current_user),
):
    enabled = await asyncio.to_thread(enabled_sources, database, user["uid"])
    return {
        "sources": [
            {**source, "enabled": source["id"] in enabled}
            for source in SOURCE_CATALOG
        ],
    }


@router.put("/hackathon-sources/{source_id}")
async def update_hackathon_source(
    source_id: str,
    enabled: bool,
    database: SqlClient = Depends(get_db_client),
    user: dict = Depends(get_current_user),
):
    if source_id not in SOURCE_IDS:
        raise not_found("Unknown hackathon source.")
    current = set(await asyncio.to_thread(enabled_sources, database, user["uid"]))
    if enabled:
        current.add(source_id)
    else:
        current.discard(source_id)
    await asyncio.to_thread(save_enabled_sources, database, user["uid"], sorted(current))
    _invalidate_hackathon_snapshots(user["uid"])
    return {"source_id": source_id, "enabled": enabled}


@router.get("/hackathons", response_model=PageResponse)
async def list_hackathons(
    cursor: str | None = None,
    limit: int = Query(DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
    database: SqlClient = Depends(get_db_client),
    user: dict = Depends(get_current_user),
):
    def load_saved_data():
        return HackathonRepository(database, user["uid"]).list_upcoming(), enabled_sources(database, user["uid"])

    async def load_records():
        manual, enabled = await asyncio.to_thread(load_saved_data)
        connected = await fetch_enabled_hackathons(enabled)
        return sorted([*manual, *connected], key=lambda item: item["starts_at"])

    records = await snapshot_read(
        f"hackathons:list:{user['uid']}",
        load_records,
        [],
        fresh_ttl=600,
        stale_ttl=CACHE_TTL_LONG,
    )
    offset = int(decode_cursor(cursor) or 0)
    page = records[offset : offset + limit]
    next_cursor = encode_cursor(str(offset + limit)) if offset + limit < len(records) else None
    return {"items": page, "next_cursor": next_cursor, "has_more": next_cursor is not None}


@router.post("/hackathons", response_model=HackathonResponse, status_code=201)
async def create_hackathon(
    hackathon: HackathonCreate,
    database: SqlClient = Depends(get_db_client),
    user: dict = Depends(get_current_user),
):
    created = await asyncio.to_thread(HackathonRepository(database, user["uid"]).create, hackathon)
    _invalidate_hackathon_snapshots(user["uid"])
    return created


@router.get("/hackathons/{hackathon_id}", response_model=HackathonResponse)
async def get_hackathon(
    hackathon_id: str,
    database: SqlClient = Depends(get_db_client),
    user: dict = Depends(get_current_user),
):
    hackathon = await asyncio.to_thread(HackathonRepository(database, user["uid"]).get, hackathon_id)
    if hackathon is None:
        raise not_found("Hackathon not found.")
    return hackathon


@router.patch("/hackathons/{hackathon_id}", response_model=HackathonResponse)
async def update_hackathon(
    hackathon_id: str,
    changes: HackathonUpdate,
    database: SqlClient = Depends(get_db_client),
    user: dict = Depends(get_current_user),
):
    updated = await asyncio.to_thread(HackathonRepository(database, user["uid"]).update, hackathon_id, changes)
    if updated is None:
        raise not_found("Hackathon not found.")
    _invalidate_hackathon_snapshots(user["uid"])
    return updated


@router.delete("/hackathons/{hackathon_id}", status_code=204)
async def delete_hackathon(
    hackathon_id: str,
    database: SqlClient = Depends(get_db_client),
    user: dict = Depends(get_current_user),
):
    if not await asyncio.to_thread(HackathonRepository(database, user["uid"]).delete, hackathon_id):
        raise not_found("Hackathon not found.")
    _invalidate_hackathon_snapshots(user["uid"])
    return Response(status_code=204)


@router.post("/hackathons/{hackathon_id}/restore", response_model=HackathonResponse)
async def restore_hackathon(
    hackathon_id: str,
    database: SqlClient = Depends(get_db_client),
    user: dict = Depends(get_current_user),
):
    repository = HackathonRepository(database, user["uid"])
    if not await asyncio.to_thread(repository.restore, hackathon_id):
        raise not_found("Hackathon not found.")
    _invalidate_hackathon_snapshots(user["uid"])
    return await asyncio.to_thread(repository.get, hackathon_id)
