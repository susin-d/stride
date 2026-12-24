"""Notifications."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.db.sql.table import Table
from app.models import Notification


def notification_to_dict(n: Notification) -> dict[str, Any]:
    """Serialize Notification model as a dictionary."""
    return {
        "id": n.id,
        "title": n.title,
        "body": n.body,
        "message": n.body,
        "type": n.type,
        "time": n.notification_time or "",
        "unread": not n.read,
        "read": n.read,
        "data": n.data or {},
        "deleted": n.deleted,
        "created_at": n.created_at.isoformat() if n.created_at else "",
        "updated_at": n.updated_at.isoformat() if n.updated_at else "",
    }


NOTIFICATIONS = Table(
    Notification,
    notification_to_dict,
    writable=frozenset(
        {
            "title", "body", "type", "read", "data", "notification_time",
        }
    ),
    aliases={"message": "body", "time": "notification_time"},
)


def mark_all_read(session: Session, user_id: str) -> int:
    """Returns how many notifications were unread."""
    statement = (
        update(Notification)
        .where(Notification.user_id == user_id, Notification.read.is_(False), Notification.deleted.is_(False))
        .values(read=True)
    )
    return session.execute(statement).rowcount


def delete_read_before(session: Session, before: datetime, limit: int) -> int:
    """Remove read notifications of all users for good; returns how many."""
    old = select(Notification.id).where(Notification.read.is_(True), Notification.created_at < before).limit(limit)
    statement = delete(Notification).where(Notification.id.in_(old)).execution_options(synchronize_session=False)
    return session.execute(statement).rowcount
