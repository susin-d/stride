"""User accounts."""

from __future__ import annotations

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.sql.values import column_value, utc_now
from app.models import User

_WRITABLE = {
    "email", "name", "display_name", "avatar_url", "password_hash", "password_salt", "google_auth", "combined_accounts",
    "pending_combine_requests", "email_verified_at",
}


def user_to_dict(u: User) -> dict[str, Any]:
    return {
        "uid": u.id,
        "email": u.email,
        "name": u.name,
        "display_name": u.display_name,
        "avatar_url": u.avatar_url,
        "password_hash": u.password_hash,
        "password_salt": u.password_salt,
        "google_auth": u.google_auth,
        "combined_accounts": u.combined_accounts or [],
        "pending_combine_requests": u.pending_combine_requests or [],
        "email_verified": u.email_verified_at is not None,
        "created_at": u.created_at.isoformat() if u.created_at else "",
        "updated_at": u.updated_at.isoformat() if u.updated_at else "",
    }


def find_users_by_email(session: Session, email: str) -> list[User]:
    # Same expression as the index ix_users_email_normalized, or every login reads the whole table
    statement = select(User).where(func.lower(func.trim(User.email)) == email.lower().strip())
    return list(session.scalars(statement.order_by(User.created_at, User.id)))


def change_user(user: User, values: dict[str, Any]) -> None:
    columns = User.__mapper__.columns
    for name in _WRITABLE & values.keys():
        if values[name] is not None or columns[name].nullable:
            setattr(user, name, column_value(columns[name], values[name]))
    user.updated_at = utc_now()


def insert_user(session: Session, uid: str, values: dict[str, Any]) -> User:
    user = User(id=uid, email="")
    change_user(user, values)
    session.add(user)
    session.flush()
    return user
