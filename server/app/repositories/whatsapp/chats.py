"""WhatsApp chats of one user."""

from collections.abc import Iterable
from datetime import datetime, timezone
from typing import Any, List, Optional

from app.core.pagination import decode_cursor, encode_cursor
from app.db import SqlClient
from app.db.sql import whatsapp as whatsapp_sql
from app.repositories.whatsapp._shared import transaction
from app.schemas.whatsapp import WhatsAppChatResponse

_CURSOR_SEPARATOR = "|"


class InvalidCursorError(ValueError):
    """The cursor did not come from an earlier page."""


def _encode_position(chat: WhatsAppChatResponse) -> str:
    return encode_cursor(_CURSOR_SEPARATOR.join((str(int(chat.pinned)), chat.updated_at.isoformat(), chat.id)))


def _decode_position(cursor: Optional[str]) -> Optional[tuple[bool, datetime, str]]:
    try:
        decoded = decode_cursor(cursor)
        if decoded is None:
            return None
        pinned, updated_at, chat_id = decoded.split(_CURSOR_SEPARATOR, 2)
        return pinned == "1", datetime.fromisoformat(updated_at), chat_id
    except ValueError as error:
        raise InvalidCursorError("Invalid pagination cursor.") from error


def list_whatsapp_chats(
    database: SqlClient,
    user_id: str,
    limit: Optional[int] = None,
    cursor: Optional[str] = None,
) -> tuple[List[WhatsAppChatResponse], Optional[str], bool]:
    """One page of chats, the cursor of the next page, and whether there is one."""
    after = _decode_position(cursor)
    with transaction(database) as session:
        rows = whatsapp_sql.list_chats(session, user_id, limit + 1 if limit else None, after)
    chats = [WhatsAppChatResponse(**row) for row in rows]
    if limit is None or len(chats) <= limit:
        return chats, None, False
    page = chats[:limit]
    return page, _encode_position(page[-1]), True


def get_whatsapp_chat(database: SqlClient, user_id: str, chat_id: str) -> Optional[WhatsAppChatResponse]:
    with transaction(database) as session:
        row = whatsapp_sql.get_chats(session, user_id, [chat_id]).get(chat_id)
    return WhatsAppChatResponse(**row) if row else None


def get_whatsapp_chat_names(database: SqlClient, user_id: str, chat_ids: Iterable[str]) -> dict[str, str]:
    with transaction(database) as session:
        return {chat_id: chat["name"] for chat_id, chat in whatsapp_sql.get_chats(session, user_id, chat_ids).items()}


def create_whatsapp_chat(database: SqlClient, user_id: str, chat_id: str, **values: Any) -> bool:
    """Returns False when the chat already exists."""
    with transaction(database) as session:
        return whatsapp_sql.ensure_chat(session, user_id, chat_id, **values)


def sync_whatsapp_chats(database: SqlClient, user_id: str, chats: list[dict[str, Any]]) -> int:
    """Create or refresh many chats at once; returns how many changed."""
    if not chats:
        return 0
    with transaction(database) as session:
        return whatsapp_sql.sync_chats(session, user_id, chats)


def update_whatsapp_chat(database: SqlClient, user_id: str, chat_id: str, values: dict[str, Any]) -> bool:
    with transaction(database) as session:
        return whatsapp_sql.update_chat(session, user_id, chat_id, values)


def mark_chat_as_read(database: SqlClient, user_id: str, chat_id: str) -> bool:
    """Returns whether there was anything unread."""
    with transaction(database) as session:
        return whatsapp_sql.set_unread(session, user_id, chat_id, 0)


def delete_whatsapp_chat(database: SqlClient, user_id: str, chat_id: str) -> bool:
    """Erase the conversation. It comes back only when a new message arrives."""
    with transaction(database) as session:
        return whatsapp_sql.clear_chat(session, user_id, chat_id, datetime.now(timezone.utc))
