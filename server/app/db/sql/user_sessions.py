"""Device sessions: who is logged in where."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import case, delete, or_, select, update
from sqlalchemy.orm import Session

from app.db.sql.values import utc_now
from app.models import UserSession

MAX_SESSIONS_PER_USER = 10
UNKNOWN_DEVICE = "Unknown device"


def clean_device_name(name: str | None) -> str:
    """A name that is safe to show, or an empty string."""
    name = (name or "").replace("<", "").replace(">", "").strip()[:255]
    return "" if "javascript:" in name.lower() else name


def _is_expired(row: UserSession) -> bool:
    expires_at = row.expires_at
    if expires_at is None:
        return False
    if expires_at.tzinfo is None:  # SQLite
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    return expires_at < utc_now()


def user_session_to_dict(s: UserSession) -> dict[str, Any]:
    return {
        "id": s.id,
        "user_id": s.user_id,
        "device_id": s.device_id,
        "device_name": s.device_name,
        "user_agent": s.user_agent,
        "ip_address": s.ip_address,
        "token_jti": s.token_jti,
        "expires_at": s.expires_at.isoformat() if s.expires_at else None,
        "revoked": bool(s.revoked),
        "revoked_at": s.revoked_at.isoformat() if s.revoked_at else None,
        "last_seen_at": s.last_seen_at.isoformat() if s.last_seen_at else None,
        "created_at": s.created_at.isoformat() if s.created_at else "",
        "updated_at": s.updated_at.isoformat() if s.updated_at else "",
        "is_expired": _is_expired(s),
    }


def insert_session(session: Session, **values: Any) -> None:
    session.add(UserSession(revoked=False, last_seen_at=utc_now(), **values))
    session.flush()


def delete_excess_sessions(session: Session, user_id: str) -> None:
    """Keep the most recently used sessions; those that already ended go first."""
    ended = case((or_(UserSession.revoked, UserSession.expires_at < utc_now()), 1), else_=0)
    excess = (
        select(UserSession.id)
        .where(UserSession.user_id == user_id)
        .order_by(ended, UserSession.last_seen_at.desc(), UserSession.id)
        .offset(MAX_SESSIONS_PER_USER)
    )
    if ids := list(session.scalars(excess)):
        session.execute(delete(UserSession).where(UserSession.id.in_(ids)))


def is_active(session: Session, jti: str) -> bool:
    """A session that does not exist (anymore) is not active."""
    row = session.execute(
        select(UserSession.revoked, UserSession.expires_at).where(UserSession.token_jti == jti)
    ).first()
    if row is None or row.revoked:
        return False
    expires_at = row.expires_at
    if expires_at is None:
        return True
    if expires_at.tzinfo is None:  # SQLite
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    return expires_at >= utc_now()


def touch(session: Session, jti: str) -> None:
    session.execute(update(UserSession).where(UserSession.token_jti == jti).values(last_seen_at=utc_now()))


def list_user_sessions(session: Session, user_id: str) -> list[dict[str, Any]]:
    statement = (
        select(UserSession).where(UserSession.user_id == user_id).order_by(UserSession.last_seen_at.desc())
    )
    return [user_session_to_dict(row) for row in session.scalars(statement)]


def get_user_session(session: Session, user_id: str, session_id: str) -> UserSession | None:
    row = session.get(UserSession, session_id)
    return row if row is not None and row.user_id == user_id else None


def revoke_sessions(session: Session, user_id: str, *conditions: Any) -> int:
    """End the user's sessions that match; returns how many."""
    now: datetime = utc_now()
    statement = (
        update(UserSession)
        .where(UserSession.user_id == user_id, UserSession.revoked.is_(False), *conditions)
        .values(revoked=True, revoked_at=now, updated_at=now)
        .execution_options(synchronize_session=False)
    )
    return session.execute(statement).rowcount
