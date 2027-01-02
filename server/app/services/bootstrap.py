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
from app.repositories import call_approvals as call_approvals_repo
from app.repositories import timetable as timetable_repo
from app.repositories import whatsapp as whatsapp_repo
from app.repositories.users import get_user_by_id
from app.services.eve.constants import WORKSPACE_PAGES
from app.services.ui_preferences import get_ui_preferences

_AUTH_ME_CACHE_PREFIX = "auth:me"
_UI_PREFS_CACHE_PREFIX = "ui:preferences"
_SCHEDULER_TZ_PREFIX = "scheduler:tz"
_NOTIFICATIONS_LIMIT = 20


def _to_jsonable(value: Any) -> Any:
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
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
    cache_key = f"{_SCHEDULER_TZ_PREFIX}:{user_id}"
    cached = cache_get(cache_key)
    if cached is not None:
        return cached or None
    prefs = timetable_repo.get_preferences(database, user_id)
    tz = prefs.timezone or ""
    cache_set(cache_key, tz, ttl=CACHE_TTL_LONG)
    return tz or None


def _load_notifications_page(database: SqlClient, user_id: str) -> dict[str, Any]:
    items, next_cursor, _ = NotificationRepository(database, user_id).list_page(None, _NOTIFICATIONS_LIMIT)
    return {
        "items": _to_jsonable(items),
        "next_cursor": next_cursor,
        "has_more": next_cursor is not None,
    }


def _load_pending_approvals(database: SqlClient, user_id: str) -> dict[str, list[dict[str, Any]]]:
    with database.batch_transaction(user_id):
        wa_list = whatsapp_repo.list_whatsapp_approvals(database, user_id)
        call_list = call_approvals_repo.list_call_approvals(database, user_id)
    return {
        "whatsapp": _to_jsonable(wa_list),
        "calls": _to_jsonable(call_list),
    }


async def get_pending_approvals(database: SqlClient, user_id: str) -> dict[str, list[dict[str, Any]]]:
    """Return both WhatsApp and Call pending approvals in one DB transaction."""
    return await asyncio.to_thread(_load_pending_approvals, database, user_id)


def _load_bootstrap_sync(
    database: SqlClient,
    user: dict,
    cached_profile: dict[str, Any] | None,
    cached_ui_prefs: dict[str, Any] | None,
) -> dict[str, Any]:
    uid = user["uid"]
    with database.batch_transaction(uid):
        profile = cached_profile if cached_profile is not None else _load_user_profile(database, user)
        ui_prefs = cached_ui_prefs if cached_ui_prefs is not None else _load_ui_preferences(database, uid)
        tz = _load_scheduler_timezone(database, uid)
        approvals = _load_pending_approvals(database, uid)
        notifications = _load_notifications_page(database, uid)
    return {
        "user": profile,
        "ui_preferences": ui_prefs,
        "scheduler_timezone": tz,
        "approvals": approvals,
        "notifications": notifications,
    }


async def get_bootstrap(database: SqlClient, user: dict) -> dict[str, Any]:
    """Return initial authenticated shell payload in one batched DB transaction."""
    uid = user["uid"]
    cached_profile = cache_get(f"{_AUTH_ME_CACHE_PREFIX}:{uid}:bootstrap")
    cached_ui_prefs = cache_get(f"{_UI_PREFS_CACHE_PREFIX}:{uid}:bootstrap")
    return await asyncio.to_thread(_load_bootstrap_sync, database, user, cached_profile, cached_ui_prefs)
