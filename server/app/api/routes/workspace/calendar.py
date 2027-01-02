"""Calendar-data route: aggregates projects, jobs, and hackathons for the calendar view."""

import asyncio
import hashlib

from fastapi import APIRouter, Depends
from app.db import SqlClient
from app.core.dependencies import resolve_db_client

from app.core.auth import get_current_user
from app.core.cache import CACHE_TTL_SHORT, cached, snapshot_read
from app.repositories import JobRepository, ProjectRepository
from app.repositories.hackathons import HackathonRepository, enabled_sources
from app.services.hackathon_sources import fetch_enabled_hackathons

router = APIRouter()

_CALENDAR_DATA_PREFIX = "workspace:calendar"


@router.get("/calendar-data")
@cached(ttl=CACHE_TTL_SHORT, prefix=_CALENDAR_DATA_PREFIX)
async def calendar_data(
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    def load_saved():
        uid = user["uid"]
        with database.batch_transaction(uid):
            hackathons = HackathonRepository(database, uid).list()
            return {
                "projects": ProjectRepository(database, uid).list(),
                "jobs": JobRepository(database, uid).list(),
                "hackathons": [
                    {**item, "source": item["source"] or "manual"} for item in hackathons if item["ends_at"]
                ],
            }, enabled_sources(database, uid)

    result, enabled = await asyncio.to_thread(load_saved)
    source_key = hashlib.sha256(",".join(sorted(enabled)).encode()).hexdigest()[:16]
    connected = await snapshot_read(
        f"hackathons:enabled:{source_key}",
        lambda: fetch_enabled_hackathons(enabled),
        [],
        fresh_ttl=600,
        stale_ttl=3600,
    )
    result["hackathons"] = [*result["hackathons"], *connected]
    return result
