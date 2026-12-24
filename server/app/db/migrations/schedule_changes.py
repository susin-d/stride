"""Corrections of the times at which Eve's schedules run."""

from __future__ import annotations

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import JSON, Boolean, Connection, DateTime, String, column, select, table, update

from app.core.cron_expression import CronExpression

_SCHEDULES = table(
    "eve_schedules", column("id", String), column("user_id", String), column("schedule_type", String),
    column("cron_expression", String), column("enabled", Boolean), column("next_run_at", DateTime(timezone=True)),
)
_SETTINGS = table("user_settings", column("user_id", String), column("category", String), column("settings", JSON))


def plan_recurring_schedules(conn: Connection) -> None:
    """Most cron expressions used to mean "24 hours from now"; plan the run they name."""
    preferences = select(_SETTINGS.c.user_id, _SETTINGS.c.settings).where(_SETTINGS.c.category == "scheduler")
    zones = {user_id: (settings or {}).get("timezone") for user_id, settings in conn.execute(preferences)}
    now = datetime.now(timezone.utc)
    recurring = select(_SCHEDULES.c.id, _SCHEDULES.c.user_id, _SCHEDULES.c.cron_expression).where(
        _SCHEDULES.c.schedule_type == "recurring", _SCHEDULES.c.enabled, _SCHEDULES.c.cron_expression.is_not(None)
    )
    for schedule_id, user_id, expression in conn.execute(recurring).all():
        try:
            next_run = CronExpression.parse(expression).next_after(now, ZoneInfo(zones.get(user_id) or "UTC"))
        except (KeyError, ValueError):
            continue  # unreadable: it is turned off after its next run
        conn.execute(update(_SCHEDULES).where(_SCHEDULES.c.id == schedule_id).values(next_run_at=next_run))
