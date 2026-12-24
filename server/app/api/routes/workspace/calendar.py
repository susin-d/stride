"""Calendar-data route: aggregates projects, jobs, and hackathons for the calendar view."""

import asyncio

from fastapi import APIRouter, Depends
from app.db import get_db_client, SqlClient

from app.core.auth import get_current_user
from app.repositories import JobRepository, ProjectRepository
from app.repositories.hackathons import HackathonRepository, enabled_sources
from app.services.hackathon_sources import fetch_enabled_hackathons

router = APIRouter()


@router.get("/calendar-data")
async def calendar_data(
    database: SqlClient = Depends(get_db_client),
    user: dict = Depends(get_current_user),
):
    def load_saved():
        uid = user["uid"]
        hackathons = HackathonRepository(database, uid).list()
        return {
            "projects": ProjectRepository(database, uid).list(),
            "jobs": JobRepository(database, uid).list(),
            "hackathons": [{**item, "source": item["source"] or "manual"} for item in hackathons if item["ends_at"]],
        }, enabled_sources(database, uid)

    result, enabled = await asyncio.to_thread(load_saved)
    result["hackathons"] += await fetch_enabled_hackathons(enabled)
    return result
