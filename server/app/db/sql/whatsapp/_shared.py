"""Shared pieces of the WhatsApp SQL: insert-if-new, time zones and media splitting."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy.dialects.postgresql import insert as postgresql_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

# Sort position of synced contacts the user has never talked to.
NO_ACTIVITY = datetime(1970, 1, 1, tzinfo=timezone.utc)

_PREVIEW_FIELDS = ("sender_name", "is_from_me", "is_eve", "timestamp", "status")
_DATA_URI_PREFIX = "data:"
# Links to WhatsApp's servers point at encrypted files, which no browser can show.
_ENCRYPTED_HOST = ".whatsapp.net/"


def insert_new(session: Session, model: Any, rows: list[dict[str, Any]]) -> set[str]:
    """Insert the rows whose ``(user_id, id)`` is not stored yet; returns the ids that were added."""
    if not rows:
        return set()
    insert = postgresql_insert if session.get_bind().dialect.name == "postgresql" else sqlite_insert
    statement = insert(model).on_conflict_do_nothing(index_elements=["user_id", "id"]).returning(model.id)
    # Without render_nulls the rows are split into a new statement wherever an empty column changes.
    return set(session.scalars(statement, rows, execution_options={"render_nulls": True}))


def as_utc(value: datetime) -> datetime:
    """SQLite returns datetimes without a zone; they are always stored in UTC."""
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def split_media(media: dict[str, Any] | None) -> tuple[dict[str, Any] | None, str | None]:
    """Separate an attachment's description from the file itself."""
    if not media:
        return None, None
    url = media.get("url") or ""
    if url.startswith(_DATA_URI_PREFIX):
        return {**media, "url": "", "has_data": True}, url
    if _ENCRYPTED_HOST in url:
        return {**media, "url": ""}, None
    return media, None


def message_preview(message: dict[str, Any]) -> dict[str, Any]:
    """The part of a message the chat list shows."""
    media = message.get("media")
    return {
        **{key: message[key] for key in _PREVIEW_FIELDS if message.get(key) is not None},
        # Previews saved by older versions can lack these.
        "id": message.get("id") or "",
        "sender_id": message.get("sender_id") or "",
        "content": message.get("content") or "",
        "media": {"type": media.get("type"), "filename": media.get("filename")} if media else None,
    }
