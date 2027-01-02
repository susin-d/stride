"""Usage routes — AI token usage summary, cost estimation, budget caps, and logs."""

import asyncio

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.cache import CACHE_TTL_SHORT, cached
from app.core.dependencies import CurrentUserId, DbClient
from app.db.session import sync_engine
from app.repositories import usage as usage_repo
from app.services import ai_budget

router = APIRouter(prefix="/usage", tags=["usage"])


class AiBudgetUpdate(BaseModel):
    enabled: bool | None = None
    monthly_soft_cap_usd: float | None = Field(default=None, ge=0, le=100_000)
    monthly_hard_cap_usd: float | None = Field(default=None, ge=0, le=100_000)


def _load_summary(user_id: str, days: int | None):
    with Session(sync_engine) as session:
        summary = usage_repo.get_summary(session, user_id, days=days)
    # Estimate total cost from token totals using blended model rates
    by_model = summary.get("by_model") or []
    est = 0.0
    for item in by_model:
        tok = int(item.get("tokens") or 0)
        est += ai_budget.estimate_cost_usd(item.get("model", ""), tok // 2, tok - tok // 2, item.get("provider", ""))
    summary["estimated_cost_usd"] = round(est, 4)
    return summary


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
                "estimated_cost_usd": ai_budget.estimate_cost_usd(
                    r.model, r.prompt_tokens, r.completion_tokens, r.provider
                ),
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


@router.get("/budget")
async def get_ai_budget(database: DbClient, user_id: CurrentUserId):
    return await asyncio.to_thread(ai_budget.get_monthly_spend_status, database, user_id)


@router.put("/budget")
async def update_ai_budget(payload: AiBudgetUpdate, database: DbClient, user_id: CurrentUserId):
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    await asyncio.to_thread(ai_budget.save_budget_settings, database, user_id, updates)
    return await asyncio.to_thread(ai_budget.get_monthly_spend_status, database, user_id)
