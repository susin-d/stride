"""Device sessions. Works on the shared database client, because tokens are checked outside of routes."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from app.core.cache import cache_invalidate_prefix
from app.db import get_db_client
from app.db.sql import user_sessions as sessions_sql
from app.models import UserSession


def _invalidate_sessions(user_id: str) -> None:
    cache_invalidate_prefix(f"auth:sessions:{user_id}")


def create_session(
    user_id: str,
    device_id: str,
    device_name: str | None,
    user_agent: str | None,
    ip_address: str | None,
    token_jti: str,
    expires_at: datetime,
) -> None:
    with get_db_client().transaction() as session:
        sessions_sql.insert_session(
            session,
            user_id=user_id,
            device_id=device_id,
            device_name=sessions_sql.clean_device_name(device_name) or sessions_sql.UNKNOWN_DEVICE,
            user_agent=user_agent[:512] if user_agent else None,
            ip_address=ip_address[:64] if ip_address else None,
            token_jti=token_jti,
            expires_at=expires_at,
        )
        sessions_sql.delete_excess_sessions(session, user_id)
    _invalidate_sessions(user_id)


def is_session_active(jti: str) -> bool:
    with get_db_client().transaction() as session:
        return sessions_sql.is_active(session, jti)


def touch_session(jti: str) -> None:
    with get_db_client().transaction() as session:
        sessions_sql.touch(session, jti)


def list_sessions(user_id: str) -> list[dict[str, Any]]:
    """All device sessions of a user."""
    with get_db_client().transaction() as session:
        return sessions_sql.list_user_sessions(session, user_id)


def rename_session(user_id: str, session_id: str, device_name: str) -> bool:
    """Returns False when there is no such session or the name is not usable."""
    name = sessions_sql.clean_device_name(device_name)
    with get_db_client().transaction() as session:
        row = sessions_sql.get_user_session(session, user_id, session_id)
        if row is None or not name:
            return False
        row.device_name = name
        return True


def revoke_session(user_id: str, session_id: str, current_jti: str | None = None) -> tuple[str, str | None]:
    """Returns ``("ok", token_jti)``, ``("self", None)``, or ``("not_found", None)``."""
    with get_db_client().transaction() as session:
        row = sessions_sql.get_user_session(session, user_id, session_id)
        if row is None:
            return "not_found", None
        if current_jti and row.token_jti == current_jti:
            return "self", None
        jti = row.token_jti
        sessions_sql.revoke_sessions(session, user_id, UserSession.id == session_id)
        return "ok", jti


def end_session(user_id: str, jti: str) -> None:
    with get_db_client().transaction() as session:
        sessions_sql.revoke_sessions(session, user_id, UserSession.token_jti == jti)


def revoke_other_sessions(user_id: str, keep_jti: str) -> int:
    with get_db_client().transaction() as session:
        return sessions_sql.revoke_sessions(session, user_id, UserSession.token_jti != keep_jti)


def revoke_all_sessions(user_id: str) -> int:
    with get_db_client().transaction() as session:
        count = sessions_sql.revoke_sessions(session, user_id)
    _invalidate_sessions(user_id)
    return count
