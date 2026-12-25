"""App bootstrap & unified approvals service.

Aggregates initial shell reads (user profile, UI preferences, scheduler timezone,
pending Eve approvals, and page-1 notifications) in parallel so high-latency
clients hydrate the shell in a single round trip.
"""

from __future__ import annotations

import asyncio
from typing import Any

from app.core.cache import CACHE_TTL_LONG, cache_get, cache_set
from app.db import SqlClient
from app.repositories import NotificationRepository
from app.repositories import timetable as timetable_repo
from app.repositories.users import get_user_by_id
from app.services.eve.constants import WORKSPACE_PAGES
from app.services.twilio import approvals as call_approvals
from app.services.ui_preferences import get_ui_preferences
from app.services.whatsapp import approvals as whatsapp_approvals

_AUTH_ME_CACHE_PREFIX = "auth:me"
_UI_PREFS_CACHE_PREFIX = "ui:preferences"
_NOTIFICATIONS_LIMIT = 20


def _to_jsonable(value: Any) -> Any:
    if isinstance(value, list):
        return [_to_jsonable(item) for item in value]
    if isinstance(value, dict):
        return {k: _to_jsonable(v) for k, v in value.items()}
    if hasattr(value, "model_dump"):
        try:
            return _to_jsonable(value.model_dump(mode="json"))
        except Exception:
            pass
    return value


def _load_user_profile(database: SqlClient, user: dict) -> dict[str, Any]:
    uid = user["uid"]
    cache_key = f"{_AUTH_ME_CACHE_PREFIX}:{uid}:bootstrap"
    cached = cache_get(cache_key)
    if cached is not None:
        return cached
    user_record = get_user_by_id(database, uid)
    if user_record:
        display_name = user_record.get("display_name")
        email = user_record.get("email")
        email_verified = bool(user_record.get("email_verified") or user_record.get("google_auth"))
    else:
        display_name = user.get("name")
        email = user.get("email")
        email_verified = bool(user.get("email_verified") or user.get("google_auth"))
    result = {
        "uid": uid,
        "email": email,
        "displayName": display_name or (email.split("@")[0] if email else "User"),
        "emailVerified": email_verified,
    }
    cache_set(cache_key, result, ttl=CACHE_TTL_LONG)
    return result


def _load_ui_preferences(database: SqlClient, user_id: str) -> dict[str, Any]:
    cache_key = f"{_UI_PREFS_CACHE_PREFIX}:{user_id}:bootstrap"
    cached = cache_get(cache_key)
    if cached is not None:
        return cached
    prefs = get_ui_preferences(database, user_id)
    result = {"preferences": prefs, "available_pages": list(WORKSPACE_PAGES)}
    cache_set(cache_key, result, ttl=CACHE_TTL_LONG)
    return result


def _load_scheduler_timezone(database: SqlClient, user_id: str) -> str | None:
    prefs = timetable_repo.get_preferences(database, user_id)
    return prefs.timezone or None


def _load_notifications_page(database: SqlClient, user_id: str) -> dict[str, Any]:
    items, next_cursor, _ = NotificationRepository(database, user_id).list_page(None, _NOTIFICATIONS_LIMIT)
    return {
        "items": _to_jsonable(items),
        "next_cursor": next_cursor,
        "has_more": next_cursor is not None,
    }


async def get_pending_approvals(database: SqlClient, user_id: str) -> dict[str, list[dict[str, Any]]]:
    """Return both WhatsApp and Call pending approvals in parallel."""
    wa_list, call_list = await asyncio.gather(
        whatsapp_approvals.list_waiting(database, user_id),
        call_approvals.list_waiting(database, user_id),
    )
    return {
        "whatsapp": _to_jsonable(wa_list),
        "calls": _to_jsonable(call_list),
    }


async def get_bootstrap(database: SqlClient, user: dict) -> dict[str, Any]:
    """Return initial authenticated shell payload in one parallelized call."""
    uid = user["uid"]
    profile, ui_prefs, tz, approvals, notifications = await asyncio.gather(
        asyncio.to_thread(_load_user_profile, database, user),
        asyncio.to_thread(_load_ui_preferences, database, uid),
        asyncio.to_thread(_load_scheduler_timezone, database, uid),
        get_pending_approvals(database, uid),
        asyncio.to_thread(_load_notifications_page, database, uid),
    )
    return {
        "user": profile,
        "ui_preferences": ui_prefs,
        "scheduler_timezone": tz,
        "approvals": approvals,
        "notifications": notifications,
    }
