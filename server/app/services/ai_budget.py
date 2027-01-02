"""AI token cost estimation and monthly soft/hard budget caps."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import SqlClient
from app.db.session import sync_engine
from app.models import AiUsage
from app.repositories import settings as settings_repo

_BUDGET_CATEGORY = "ai_budget"

# Approximate USD per 1,000,000 tokens: (input_per_1m, output_per_1m)
_MODEL_PRICING: tuple[tuple[str, tuple[float, float]], ...] = (
    ("gpt-4o-mini", (0.15, 0.60)),
    ("gpt-4o", (2.50, 10.00)),
    ("gpt-5", (1.25, 10.00)),
    ("claude-sonnet", (3.00, 15.00)),
    ("claude-haiku", (0.80, 4.00)),
    ("claude-opus", (15.00, 75.00)),
    ("gemini-2.5-flash", (0.15, 0.60)),
    ("gemini-2.5-pro", (1.25, 10.00)),
    ("gemini-2.0-flash", (0.10, 0.40)),
    ("llama-3.3-70b", (0.59, 0.79)),
    ("llama-3.1-8b", (0.05, 0.08)),
    (":free", (0.0, 0.0)),
    ("openrouter/free", (0.0, 0.0)),
    ("ollama", (0.0, 0.0)),
)
_DEFAULT_RATE = (0.50, 1.50)

DEFAULT_BUDGET_SETTINGS: dict[str, Any] = {
    "enabled": False,
    "monthly_soft_cap_usd": 10.0,
    "monthly_hard_cap_usd": 25.0,
}


def rate_for_model(model: str, provider: str = "") -> tuple[float, float]:
    combined = f"{provider}:{model}".lower()
    for pattern, rate in _MODEL_PRICING:
        if pattern in combined:
            return rate
    return _DEFAULT_RATE


def estimate_cost_usd(
    model: str,
    prompt_tokens: int,
    completion_tokens: int,
    provider: str = "",
) -> float:
    in_rate, out_rate = rate_for_model(model, provider)
    cost = (max(0, prompt_tokens) * in_rate + max(0, completion_tokens) * out_rate) / 1_000_000.0
    return round(cost, 6)


def get_budget_settings(database: SqlClient, user_id: str) -> dict[str, Any]:
    saved = settings_repo.load_setting(database, user_id, _BUDGET_CATEGORY) or {}
    return {**DEFAULT_BUDGET_SETTINGS, **(saved if isinstance(saved, dict) else {})}


def save_budget_settings(database: SqlClient, user_id: str, updates: dict[str, Any]) -> dict[str, Any]:
    merged = {**get_budget_settings(database, user_id), **updates}
    settings_repo.save_setting(database, user_id, _BUDGET_CATEGORY, merged, replace=True)
    return merged


def get_monthly_spend_status(database: SqlClient, user_id: str) -> dict[str, Any]:
    """Compute current calendar-month estimated USD spend vs configured caps."""
    now = datetime.now(timezone.utc)
    month_start = datetime(now.year, now.month, 1, tzinfo=timezone.utc)
    with Session(sync_engine) as session:
        rows = session.execute(
            select(
                AiUsage.provider,
                AiUsage.model,
                func.coalesce(func.sum(AiUsage.prompt_tokens), 0),
                func.coalesce(func.sum(AiUsage.completion_tokens), 0),
            )
            .where(AiUsage.user_id == user_id, AiUsage.created_at >= month_start)
            .group_by(AiUsage.provider, AiUsage.model)
        ).all()

    spent = sum(
        estimate_cost_usd(model, int(prompt or 0), int(completion or 0), provider)
        for provider, model, prompt, completion in rows
    )
    spent = round(spent, 4)
    prefs = get_budget_settings(database, user_id)
    soft_cap = float(prefs.get("monthly_soft_cap_usd") or 0)
    hard_cap = float(prefs.get("monthly_hard_cap_usd") or 0)
    enabled = bool(prefs.get("enabled"))
    return {
        "enabled": enabled,
        "month": month_start.strftime("%Y-%m"),
        "estimated_cost_usd": spent,
        "monthly_soft_cap_usd": soft_cap,
        "monthly_hard_cap_usd": hard_cap,
        "soft_exceeded": enabled and soft_cap > 0 and spent >= soft_cap,
        "hard_exceeded": enabled and hard_cap > 0 and spent >= hard_cap,
    }
