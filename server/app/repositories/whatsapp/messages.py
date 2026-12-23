"""WhatsApp messages of one user."""

from collections.abc import Iterable
from datetime import datetime
from typing import Any, List, Optional

from app.db import SqlClient
from app.db.sql import whatsapp as whatsapp_sql
from app.repositories.whatsapp._shared import transaction
from app.schemas.whatsapp import WhatsAppMediaAttachment, WhatsAppMessageResponse


def list_whatsapp_messages(
    database: SqlClient,
    user_id: str,
    chat_id: str,
    limit: int = 50,
    before: Optional[datetime] = None,
    before_id: Optional[str] = None,
) -> List[WhatsAppMessageResponse]:
    """The newest messages, oldest first. Pass the oldest one already loaded to get the page before it."""
    position = (before, before_id) if before else None
    with transaction(database) as session:
        rows = whatsapp_sql.list_messages(session, user_id, chat_id, limit, position)
    return [WhatsAppMessageResponse(**row) for row in rows]


def get_whatsapp_message(
    database: SqlClient, user_id: str, chat_id: str, message_id: str
) -> Optional[WhatsAppMessageResponse]:
    with transaction(database) as session:
        row = whatsapp_sql.get_message(session, user_id, chat_id, message_id)
    return WhatsAppMessageResponse(**row) if row else None


def get_whatsapp_media_data(database: SqlClient, user_id: str, chat_id: str, message_id: str) -> Optional[str]:
    """The message's attachment as a data URI."""
    with transaction(database) as session:
        return whatsapp_sql.load_media_data(session, user_id, chat_id, message_id)


def save_whatsapp_messages(
    database: SqlClient, user_id: str, messages: Iterable[WhatsAppMessageResponse], count_unread: bool = True
) -> set[str]:
    """Store messages that are not known yet, with their chats; returns the new ids."""
    payloads = [message.model_dump() for message in messages]
    if not payloads:
        return set()
    with transaction(database) as session:
        return whatsapp_sql.add_messages(session, user_id, payloads, count_unread)


def save_whatsapp_message(
    database: SqlClient, user_id: str, chat_id: str, message: WhatsAppMessageResponse
) -> bool:
    """Store one message and create its chat if needed; returns False when it was already stored."""
    with transaction(database) as session:
        whatsapp_sql.ensure_chat(session, user_id, chat_id, is_group=chat_id.endswith("@g.us"))
        return bool(whatsapp_sql.add_messages(session, user_id, [{**message.model_dump(), "chat_id": chat_id}]))


def update_whatsapp_message(
    database: SqlClient, user_id: str, chat_id: str, message_id: str, values: dict[str, Any]
) -> bool:
    """Returns False when the message does not exist."""
    with transaction(database) as session:
        return whatsapp_sql.update_message(session, user_id, chat_id, message_id, values)


def add_message_reaction(
    database: SqlClient,
    user_id: str,
    chat_id: str,
    message_id: str,
    emoji: str,
    sender: str = "me",
    sender_name: Optional[str] = None,
) -> Optional[WhatsAppMessageResponse]:
    """Replace the sender's reaction (an empty emoji removes it); returns the message, if it exists."""
    with transaction(database) as session:
        message = whatsapp_sql.get_message(session, user_id, chat_id, message_id)
        if not message:
            return None
        reactions = [
            reaction for reaction in message["reactions"] if sender not in (reaction.get("sender"), reaction.get("sender_id"))
        ]
        if emoji:
            reactions.append({"emoji": emoji, "sender": sender, **({"sender_name": sender_name} if sender_name else {})})
        whatsapp_sql.update_message(session, user_id, chat_id, message_id, {"reactions": reactions})
    return WhatsAppMessageResponse(**{**message, "reactions": reactions})


def delete_whatsapp_message(database: SqlClient, user_id: str, chat_id: str, message_id: str) -> bool:
    with transaction(database) as session:
        return whatsapp_sql.remove_message(session, user_id, chat_id, message_id)


def update_message_status(
    database: SqlClient, user_id: str, chat_id: str, message_ids: Iterable[str], status: str
) -> int:
    """Move messages forward to a delivery status; returns how many changed."""
    with transaction(database) as session:
        return whatsapp_sql.raise_status(session, user_id, chat_id, message_ids, status)


def without_media_file(message: WhatsAppMessageResponse) -> WhatsAppMessageResponse:
    """The message as clients see it: an attached file is described, not included."""
    if not message.media:
        return message
    media, _ = whatsapp_sql.split_media(message.media.model_dump())
    return message.model_copy(update={"media": WhatsAppMediaAttachment(**media)})
