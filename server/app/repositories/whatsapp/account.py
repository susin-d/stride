"""The user's linked WhatsApp account and WhatsApp preferences, kept with their other settings."""

from datetime import datetime, timezone
from typing import Optional

from app.core.config import settings as app_settings
from app.db import SqlClient
from app.db.sql import whatsapp as whatsapp_sql
from app.repositories.settings import load_setting, save_setting
from app.schemas.whatsapp import WhatsAppSettings, WhatsAppStatusResponse

_SESSION = "whatsapp_session"
_SETTINGS = "whatsapp"


def get_whatsapp_status(database: SqlClient, user_id: str) -> WhatsAppStatusResponse:
    data = load_setting(database, user_id, _SESSION) or {}
    preferences = load_setting(database, user_id, _SETTINGS) or {}
    return WhatsAppStatusResponse(
        connected=bool(data.get("connected", False)),
        phone_number=data.get("phone_number"),
        push_name=data.get("push_name"),
        last_sync_at=data.get("last_sync_at"),
        auto_reply_enabled=bool(preferences.get("auto_reply_enabled", False)),
    )


def save_whatsapp_session(
    database: SqlClient,
    user_id: str,
    connected: bool,
    phone_number: Optional[str] = None,
    push_name: Optional[str] = None,
) -> None:
    save_setting(
        database,
        user_id,
        _SESSION,
        {
            "connected": connected,
            "phone_number": phone_number,
            "push_name": push_name,
            "last_sync_at": datetime.now(timezone.utc),
        },
        replace=True,
    )


def clear_whatsapp_session(database: SqlClient, user_id: str) -> None:
    save_whatsapp_session(database, user_id, connected=False)


def get_whatsapp_settings(database: SqlClient, user_id: str) -> WhatsAppSettings:
    """Saved preferences on top of the server's defaults."""
    defaults = {
        "eve_tag": app_settings.whatsapp_eve_tag,
        "owner_name": app_settings.whatsapp_owner_name,
        "owner_aliases": app_settings.whatsapp_owner_aliases,
        "my_number": app_settings.whatsapp_my_number,
        "my_jid": app_settings.whatsapp_my_jid,
    }
    saved = load_setting(database, user_id, _SETTINGS) or {}
    # An emptied identity field means "use the default"; an emptied keyword list stays empty.
    chosen = {key: value for key, value in saved.items() if value or key not in defaults}
    return WhatsAppSettings(**{**defaults, **chosen})


def save_whatsapp_settings(database: SqlClient, user_id: str, settings: WhatsAppSettings) -> None:
    save_setting(database, user_id, _SETTINGS, settings.model_dump())


def delete_all_whatsapp_data(database: SqlClient, user_id: str) -> None:
    """Erase every chat and message; settings are removed with the user's other settings."""
    with database.transaction() as session:
        whatsapp_sql.delete_user_data(session, user_id)
        whatsapp_sql.delete_user_approvals(session, user_id)
