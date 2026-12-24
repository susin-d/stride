"""A user's saved settings, and integrations that allow one account (GitHub, Google Drive).

Each is one JSON object. ``save_*`` keeps the fields it is not given and notes the time in ``updated_at``.
"""

from typing import Any

from app.db import SqlClient
from app.db.sql import settings as settings_sql

_INTEGRATION_PREFIX = "integration:"


def load_setting(database: SqlClient, user_id: str, name: str) -> dict[str, Any] | None:
    with database.transaction() as session:
        return settings_sql.load_setting(session, user_id, name)


def save_setting(
    database: SqlClient, user_id: str, name: str, values: dict[str, Any], *, replace: bool = False
) -> dict[str, Any]:
    """Returns everything that is saved now."""
    with database.transaction() as session:
        return settings_sql.save_setting(session, user_id, name, values, replace)


def load_integration(database: SqlClient, user_id: str, provider: str) -> dict[str, Any] | None:
    return load_setting(database, user_id, _INTEGRATION_PREFIX + provider)


def save_integration(database: SqlClient, user_id: str, provider: str, values: dict[str, Any]) -> None:
    save_setting(database, user_id, _INTEGRATION_PREFIX + provider, values)


def delete_integration(database: SqlClient, user_id: str, provider: str) -> None:
    with database.transaction() as session:
        settings_sql.delete_setting(session, user_id, _INTEGRATION_PREFIX + provider)
