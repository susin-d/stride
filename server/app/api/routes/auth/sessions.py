"""Device session management — list, rename, revoke for multi-device."""

import asyncio

from fastapi import APIRouter, status

from app.core.auth import forget_session_check, forget_session_checks
from app.core.cache import CACHE_TTL_SHORT, cache_invalidate_prefix, cached
from app.core.dependencies import CurrentUser
from app.core.errors import bad_request, not_found
from app.core.whatsapp_ws_manager import whatsapp_ws_manager
from app.repositories import user_sessions

router = APIRouter(prefix="/auth/sessions", tags=["auth"])
logout_router = APIRouter(prefix="/auth", tags=["auth"])

_SESSIONS_PREFIX = "auth:sessions"


def _invalidate_user_sessions(user_id: str) -> None:
    cache_invalidate_prefix(f"{_SESSIONS_PREFIX}:{user_id}")


@logout_router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(user: CurrentUser):
    """End the session of the token that makes this request."""
    if jti := user.get("jti"):
        await asyncio.to_thread(user_sessions.end_session, user["uid"], jti)
        forget_session_check(jti)
        _invalidate_user_sessions(user["uid"])


@router.get("", response_model=dict)
@cached(ttl=CACHE_TTL_SHORT, prefix=_SESSIONS_PREFIX)
async def list_sessions(user: CurrentUser):
    jti = user.get("jti")
    rows = await asyncio.to_thread(user_sessions.list_sessions, user["uid"])
    for row in rows:
        row["is_current"] = bool(jti and row.get("token_jti") == jti)
    return {"sessions": rows, "current_jti": jti}


@router.patch("/{session_id}", response_model=dict)
async def rename_session(
    session_id: str,
    payload: dict,
    user: CurrentUser,
):
    name = str(payload.get("device_name") or "").strip()
    if not name or len(name) > 255:
        raise bad_request("Device name must be 1-255 characters.")
    if "<" in name or ">" in name or "javascript:" in name.lower():
        raise bad_request("Invalid device name.")

    ok = await asyncio.to_thread(user_sessions.rename_session, user["uid"], session_id, name)
    if not ok:
        raise not_found("Session not found.")
    _invalidate_user_sessions(user["uid"])
    return {"ok": True}


@router.delete("/{session_id}", response_model=dict)
async def revoke_session(
    session_id: str,
    user: CurrentUser,
):
    jti = user.get("jti")
    outcome, revoked_jti = await asyncio.to_thread(
        user_sessions.revoke_session, user["uid"], session_id, jti
    )
    if outcome == "not_found":
        raise not_found("Session not found.")
    if outcome == "self":
        raise bad_request("Cannot revoke current session via this endpoint. Use logout.")
    forget_session_check(revoked_jti)
    _invalidate_user_sessions(user["uid"])
    await whatsapp_ws_manager.broadcast_to_user(user["uid"], {"type": "session_revoked", "jti": revoked_jti})
    return {"ok": True, "revoked_jti": revoked_jti}


@router.post("/revoke-others", response_model=dict)
async def revoke_others(user: CurrentUser):
    jti = user.get("jti")
    if not jti:
        raise bad_request("Current session has no jti — please re-login.")

    count = await asyncio.to_thread(user_sessions.revoke_other_sessions, user["uid"], jti)
    forget_session_checks()
    _invalidate_user_sessions(user["uid"])
    if count:
        await whatsapp_ws_manager.broadcast_to_user(
            user["uid"], {"type": "sessions_revoked_others", "keep_jti": jti}
        )
    return {"revoked_count": count}
