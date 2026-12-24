"""The user's names on competitive coding sites."""

from typing import Any

from app.db import SqlClient
from app.repositories.settings import load_setting, save_setting

_SETTING = "competitive-coding"
_OLD_SETTING = "competitive-programming"


def load_coding_profile(database: SqlClient, user_id: str) -> dict[str, Any] | None:
    return load_setting(database, user_id, _SETTING) or load_setting(database, user_id, _OLD_SETTING)


def save_coding_profile(database: SqlClient, user_id: str, profile: dict[str, Any]) -> dict[str, Any]:
    return save_setting(database, user_id, _SETTING, profile)
