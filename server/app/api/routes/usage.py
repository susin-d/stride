"""Usage routes — AI token usage summary and logs."""

import asyncio

from fastapi import APIRouter, Query
from sqlalchemy.orm import Session

from app.core.cache import CACHE_TTL_SHORT, cached
from app.core.dependencies import CurrentUserId
from app.db.session import sync_engine
from app.repositories import usage as usage_repo

router = APIRouter(prefix="/usage", tags=["usage"])


def _load_summary(user_id: str, days: int | None):
    with Session(sync_engine) as session:
        return usage_repo.get_summary(session, user_id, days=days)


def _load_logs(user_id: str, limit: int, provider: str | None, days: int | None):
    with Session(sync_engine) as session:
        rows = usage_repo.list_usage(session, user_id, limit=limit, provider=provider, days=days)
        return [
            {
                "id": r.id,
                "provider": r.provider,
                "model": r.model,
                "kind": r.kind,
                "prompt_tokens": r.prompt_tokens,
                "completion_tokens": r.completion_tokens,
                "total_tokens": r.total_tokens,
                "created_at": r.created_at.isoformat() if r.created_at else "",
            }
            for r in rows
        ]


@router.get("/summary")
@cached(ttl=CACHE_TTL_SHORT, prefix="usage:summary")
async def get_usage_summary(
    user_id: CurrentUserId,
    days: int | None = Query(default=None, ge=1, le=365, description="Filter last N days"),
):
    return await asyncio.to_thread(_load_summary, user_id, days)


@router.get("/logs")
@cached(ttl=CACHE_TTL_SHORT, prefix="usage:logs")
async def get_usage_logs(
    user_id: CurrentUserId,
    limit: int = Query(default=50, ge=1, le=200),
    provider: str | None = None,
    days: int | None = Query(default=None, ge=1, le=365),
):
    return await asyncio.to_thread(_load_logs, user_id, limit, provider, days)
