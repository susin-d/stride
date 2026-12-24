"""Eve memory settings — single responsibility: auto-remember preference persistence.

Stored in the user's ``eve-memory`` setting. Default is ON per product decision.
"""

from app.db import SqlClient
from app.repositories.settings import load_setting

EVE_MEMORY_SETTINGS_DOC = "eve-memory"
DEFAULT_AUTO_REMEMBER = True


def load_memory_settings(database: SqlClient, user_id: str) -> dict:
    """Load raw settings dict; empty dict when unset."""
    return load_setting(database, user_id, EVE_MEMORY_SETTINGS_DOC) or {}


def resolve_auto_remember(database: SqlClient, user_id: str) -> bool:
    """Resolve the auto-remember toggle; defaults to ON when never saved."""
    data = load_memory_settings(database, user_id)
    value = data.get("auto_remember")
    if value is None:
        return DEFAULT_AUTO_REMEMBER
    return bool(value)
