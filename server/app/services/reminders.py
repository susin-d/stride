"""Timetable pre-block reminders, quiet hours, and notification preference management."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select

from app.core.cache import cache_get, cache_set
from app.db import SqlClient
from app.models import Notification, TimetableBlock
from app.repositories import settings as settings_repo
from app.services.user_time import user_zone

logger = logging.getLogger(__name__)

NOTIFICATION_PREFS_CATEGORY = "notification_preferences"

DEFAULT_NOTIFICATION_PREFS: dict[str, Any] = {
    "pre_block_minutes": 10,
    "timetable_reminders_enabled": True,
    "quiet_hours_enabled": False,
    "quiet_hours_start": "22:00",
    "quiet_hours_end": "07:00",
    "daily_digest_enabled": True,
    "digest_time": "08:00",
}


def get_notification_prefs(database: SqlClient, user_id: str) -> dict[str, Any]:
    saved = settings_repo.load_setting(database, user_id, NOTIFICATION_PREFS_CATEGORY) or {}
    return {**DEFAULT_NOTIFICATION_PREFS, **(saved if isinstance(saved, dict) else {})}


def save_notification_prefs(database: SqlClient, user_id: str, updates: dict[str, Any]) -> dict[str, Any]:
    merged = {**get_notification_prefs(database, user_id), **updates}
    settings_repo.save_setting(database, user_id, NOTIFICATION_PREFS_CATEGORY, merged, replace=True)
    return merged


def _hhmm_to_minutes(value: str) -> int:
    try:
        hours, mins = str(value).split(":", 1)
        return max(0, min(23, int(hours))) * 60 + max(0, min(59, int(mins)))
    except (ValueError, AttributeError):
        return 0


def is_in_quiet_hours(prefs: dict[str, Any], local_dt: datetime) -> bool:
    """Whether ``local_dt`` falls within the user's configured quiet hours."""
    if not prefs.get("quiet_hours_enabled"):
        return False
    now_mins = local_dt.hour * 60 + local_dt.minute
    start_mins = _hhmm_to_minutes(prefs.get("quiet_hours_start", "22:00"))
    end_mins = _hhmm_to_minutes(prefs.get("quiet_hours_end", "07:00"))
    if start_mins == end_mins:
        return False
    if start_mins < end_mins:
        return start_mins <= now_mins < end_mins
    # Wraps across midnight (e.g. 22:00 -> 07:00)
    return now_mins >= start_mins or now_mins < end_mins


def send_upcoming_block_reminders(database: SqlClient, stop_event: Any = None) -> dict[str, Any]:
    """Create notifications for timetable blocks starting within the user's pre-block window."""
    now_utc = datetime.now(timezone.utc)
    max_window = now_utc + timedelta(minutes=60)
    sent = 0

    with database.transaction() as session:
        blocks = list(
            session.scalars(
                select(TimetableBlock)
                .where(
                    TimetableBlock.deleted.is_(False),
                    TimetableBlock.status == "scheduled",
                    TimetableBlock.start_at > now_utc,
                    TimetableBlock.start_at <= max_window,
                )
                .limit(200)
            )
        )
        prefs_cache: dict[str, dict[str, Any]] = {}
        for block in blocks:
            if stop_event is not None and stop_event.is_set():
                break
            dedup_key = f"reminder:block:{block.user_id}:{block.id}"
            if cache_get(dedup_key):
                continue
            prefs = prefs_cache.get(block.user_id)
            if prefs is None:
                prefs = get_notification_prefs(database, block.user_id)
                prefs_cache[block.user_id] = prefs
            if not prefs.get("timetable_reminders_enabled", True):
                continue
            lead_minutes = max(1, min(60, int(prefs.get("pre_block_minutes") or 10)))
            starts_at = block.start_at if block.start_at.tzinfo else block.start_at.replace(tzinfo=timezone.utc)
            minutes_until = (starts_at - now_utc).total_seconds() / 60.0
            if minutes_until > lead_minutes:
                continue
            local_now = now_utc.astimezone(user_zone(database, block.user_id))
            if is_in_quiet_hours(prefs, local_now):
                continue

            session.add(
                Notification(
                    user_id=block.user_id,
                    title=f"Starting soon: {block.title}",
                    body=f"Starts in {max(1, int(round(minutes_until)))} min.",
                    type="timetable_reminder",
                    read=False,
                    data={"block_id": block.id, "todo_id": block.todo_id},
                )
            )
            cache_set(dedup_key, "1", ttl=7200)
            sent += 1

    return {"job": "timetable_reminders", "sent": sent}
