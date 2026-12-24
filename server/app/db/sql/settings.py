"""Settings and single-account integrations: one JSON object per user and category."""

from __future__ import annotations

from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db.sql.values import json_safe, utc_now
from app.models import UserSetting


def _find(session: Session, user_id: str, category: str) -> UserSetting | None:
    return session.scalar(select(UserSetting).where(UserSetting.user_id == user_id, UserSetting.category == category))


def load_setting(session: Session, user_id: str, category: str) -> dict[str, Any] | None:
    setting = _find(session, user_id, category)
    return dict(setting.settings or {}) if setting else None


def save_setting(session: Session, user_id: str, category: str, values: dict[str, Any], replace: bool) -> dict[str, Any]:
    setting = _find(session, user_id, category)
    if setting is None:
        setting = UserSetting(user_id=user_id, category=category)
        session.add(setting)
    kept = {} if replace else (setting.settings or {})
    setting.settings = json_safe({**kept, **values, "updated_at": utc_now()})
    return dict(setting.settings)


def delete_setting(session: Session, user_id: str, category: str) -> None:
    session.execute(delete(UserSetting).where(UserSetting.user_id == user_id, UserSetting.category == category))
