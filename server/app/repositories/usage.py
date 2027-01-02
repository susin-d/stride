"""Repository for AI token usage logs — thin data access, no business logic."""

from datetime import datetime, timezone, timedelta
from typing import Any

from sqlalchemy import select, func, and_
from sqlalchemy.orm import Session

from app.models import AiUsage


def create_usage(
    session: Session,
    user_id: str,
    provider: str,
    model: str,
    kind: str,
    prompt_tokens: int,
    completion_tokens: int,
    total_tokens: int,
) -> AiUsage:
    entry = AiUsage(
        user_id=user_id,
        provider=provider,
        model=model,
        kind=kind,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        total_tokens=total_tokens,
        created_at=datetime.now(timezone.utc),
    )
    session.add(entry)
    session.commit()
    session.refresh(entry)
    return entry


def list_usage(
    session: Session,
    user_id: str,
    limit: int = 100,
    provider: str | None = None,
    days: int | None = None,
) -> list[AiUsage]:
    stmt = select(AiUsage).where(AiUsage.user_id == user_id).order_by(AiUsage.created_at.desc())
    if provider:
        stmt = stmt.where(AiUsage.provider == provider)
    if days:
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        stmt = stmt.where(AiUsage.created_at >= cutoff)
    stmt = stmt.limit(limit)
    return list(session.scalars(stmt).all())


def get_summary(session: Session, user_id: str, days: int | None = None) -> dict[str, Any]:
    """Aggregate totals, by provider/model and daily buckets for last 7/30 days."""
    base_where = [AiUsage.user_id == user_id]
    if days:
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        base_where.append(AiUsage.created_at >= cutoff)

    # Query 1: scalar totals + longest single log in one scan.
    stmt_totals = select(
        func.coalesce(func.sum(AiUsage.prompt_tokens), 0),
        func.coalesce(func.sum(AiUsage.completion_tokens), 0),
        func.coalesce(func.sum(AiUsage.total_tokens), 0),
        func.count(AiUsage.id),
        func.coalesce(func.max(AiUsage.total_tokens), 0),
    ).where(and_(*base_where))
    prompt, completion, total, count, longest_session = session.execute(stmt_totals).one()

    # Query 2: grouped by (date, provider, model) — derives by_provider, by_model,
    # daily totals, and daily_by_model in memory instead of 4 extra table scans.
    day_col = func.date(AiUsage.created_at)
    stmt_breakdown = (
        select(
            day_col,
            AiUsage.provider,
            AiUsage.model,
            func.coalesce(func.sum(AiUsage.total_tokens), 0),
            func.count(AiUsage.id),
        )
        .where(and_(*base_where))
        .group_by(day_col, AiUsage.provider, AiUsage.model)
        .order_by(day_col)
    )

    provider_totals: dict[str, list[int]] = {}
    model_totals: dict[tuple[str, str], list[int]] = {}
    daily_totals: dict[str, list[int]] = {}
    daily_by_model_map: dict[str, dict[str, int]] = {}
    model_set: set[str] = set()

    for day_val, provider, model, tokens, reqs in session.execute(stmt_breakdown).all():
        ds = str(day_val)
        tok = int(tokens or 0)
        req = int(reqs or 0)

        p_acc = provider_totals.setdefault(provider, [0, 0])
        p_acc[0] += tok
        p_acc[1] += req

        m_acc = model_totals.setdefault((model, provider), [0, 0])
        m_acc[0] += tok
        m_acc[1] += req

        d_acc = daily_totals.setdefault(ds, [0, 0])
        d_acc[0] += tok
        d_acc[1] += req

        model_set.add(model)
        day_models = daily_by_model_map.setdefault(ds, {})
        day_models[model] = day_models.get(model, 0) + tok

    by_provider = [
        {"provider": provider, "tokens": acc[0], "requests": acc[1]}
        for provider, acc in provider_totals.items()
    ]
    by_model = sorted(
        (
            {"model": model, "provider": provider, "tokens": acc[0], "requests": acc[1]}
            for (model, provider), acc in model_totals.items()
        ),
        key=lambda x: x["tokens"],
        reverse=True,
    )
    all_dates = sorted(daily_totals.keys())
    daily = [{"date": ds, "tokens": daily_totals[ds][0], "requests": daily_totals[ds][1]} for ds in all_dates]
    daily_by_model = [{"date": ds, "by_model": daily_by_model_map.get(ds, {})} for ds in all_dates]
    peak_tokens = max((r["tokens"] for r in daily), default=0)

    from datetime import date as date_cls

    def parse_d(s: str):
        try:
            return date_cls.fromisoformat(s)
        except Exception:
            return None

    dates_with = {parsed for ds in all_dates if (parsed := parse_d(ds))}
    today = datetime.now(timezone.utc).date()
    current_streak = 0
    cursor = today
    while cursor in dates_with:
        current_streak += 1
        cursor = cursor - timedelta(days=1)

    sorted_dates = sorted(dates_with)
    longest_streak = 0
    run = 0
    prev = None
    for d in sorted_dates:
        if prev and (d - prev).days == 1:
            run += 1
        else:
            run = 1
        if run > longest_streak:
            longest_streak = run
        prev = d

    return {
        "total_prompt_tokens": prompt,
        "total_completion_tokens": completion,
        "total_tokens": total,
        "total_requests": count,
        "by_provider": by_provider,
        "by_model": by_model,
        "daily": daily,
        "daily_by_model": daily_by_model,
        "peak_tokens": peak_tokens,
        "longest_session_tokens": longest_session or 0,
        "current_streak": current_streak,
        "longest_streak": longest_streak,
        "model_list": sorted(model_set),
    }
