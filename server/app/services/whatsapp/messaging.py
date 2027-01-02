"""WhatsApp chat listing, message history, sending and reactions."""

import asyncio
import base64
import binascii
import logging
from datetime import datetime, timezone
from typing import Any, List, Optional

from app.core.cache import cache_get, cache_set
from app.core.whatsapp_ws_manager import whatsapp_ws_manager
from app.db import SqlClient
from app.repositories import whatsapp as whatsapp_repo
from app.schemas.whatsapp import (
    WhatsAppChatListResponse,
    WhatsAppChatResponse,
    WhatsAppMediaAttachment,
    WhatsAppMessageResponse,
)
from app.services.whatsapp import worker_client
from app.services.whatsapp.eve_ai import handle_eve_response
from app.services.whatsapp.mapping import parse_message
from app.services.whatsapp.outbound import new_message_id, send_to_worker, store_and_send
from app.services.whatsapp.session import ensure_eve_chat
from app.services.whatsapp_trigger import should_eve_reply

logger = logging.getLogger(__name__)

_RECOVERY_INTERVAL_S = 30


def _list_chats_sync(
    database: SqlClient,
    user_id: str,
    limit: int,
    cursor: Optional[str],
):
    with database.batch_transaction(user_id):
        page = whatsapp_repo.list_whatsapp_chats(database, user_id, limit, cursor)
        # Eve's chat is pinned, so a first page without it means it does not exist yet.
        if not cursor and not any(chat.is_eve for chat in page[0]):
            if ensure_eve_chat(database, user_id):
                page = whatsapp_repo.list_whatsapp_chats(database, user_id, limit)
        return page


async def list_chats(
    database: SqlClient,
    user_id: str,
    limit: int = 30,
    cursor: Optional[str] = None,
) -> WhatsAppChatListResponse:
    chats, next_cursor, has_more = await asyncio.to_thread(_list_chats_sync, database, user_id, limit, cursor)
    return WhatsAppChatListResponse(items=chats, next_cursor=next_cursor, has_more=has_more)


async def _recover_missed_messages(database: SqlClient, user_id: str, chat_id: str) -> None:
    """Store messages the worker has but whose webhook never arrived, at most every half minute per chat.

    Webhooks are sent again until they arrive, so this rarely finds anything.
    """
    checked = f"whatsapp_recovered:{user_id}:{chat_id}"
    if cache_get(checked):
        return
    cache_set(checked, True, ttl=_RECOVERY_INTERVAL_S)
    try:
        found = await worker_client.fetch_messages(user_id, chat_id)
    except worker_client.WorkerError as error:
        logger.debug("Showing stored messages only: %s", error)
        return
    messages = [parse_message(data, chat_id) for data in found if data.get("id")]
    await asyncio.to_thread(whatsapp_repo.save_whatsapp_messages, database, user_id, messages, False)


async def get_messages(
    database: SqlClient,
    user_id: str,
    chat_id: str,
    limit: int = 50,
    before: Optional[datetime] = None,
    before_id: Optional[str] = None,
) -> List[WhatsAppMessageResponse]:
    if chat_id != "eve" and before is None:
        await _recover_missed_messages(database, user_id, chat_id)
    return await asyncio.to_thread(
        whatsapp_repo.list_whatsapp_messages, database, user_id, chat_id, limit, before, before_id
    )


async def get_media(database: SqlClient, user_id: str, chat_id: str, message_id: str) -> Optional[tuple[bytes, str]]:
    """The attached file and its type, or None when it is not stored."""
    data_uri = await asyncio.to_thread(whatsapp_repo.get_whatsapp_media_data, database, user_id, chat_id, message_id)
    if not data_uri:
        return None
    header, _, encoded = data_uri.partition(",")
    try:
        content = base64.b64decode(encoded, validate=True)
    except binascii.Error:
        logger.warning("Attachment of WhatsApp message %s is damaged", message_id)
        return None
    return content, header.removeprefix("data:").removesuffix(";base64") or "application/octet-stream"


async def send_message(
    database: SqlClient,
    user_id: str,
    chat_id: str,
    content: str,
    media: Optional[WhatsAppMediaAttachment] = None,
    reply_to_message_id: Optional[str] = None,
) -> WhatsAppMessageResponse:
    """Send a message as the user. Its status tells whether WhatsApp accepted it."""
    message = WhatsAppMessageResponse(
        id=new_message_id(),
        chat_id=chat_id,
        sender_id="me",
        sender_name="Me",
        is_from_me=True,
        content=content,
        timestamp=datetime.now(timezone.utc),
        status="sent",
        media=media,
        reply_to_message_id=reply_to_message_id,
    )
    return await store_and_send(database, user_id, message)


async def answer_with_eve(database: SqlClient, user_id: str, message: WhatsAppMessageResponse) -> None:
    """Let Eve reply to a message the user sent from Stride, when it asks for her."""
    user_settings = await asyncio.to_thread(whatsapp_repo.get_whatsapp_settings, database, user_id)
    if should_eve_reply(message.chat_id, message.content, user_settings, sender_id="me", sender_name="Me"):
        await handle_eve_response(database, user_id, message.chat_id, message.content, from_owner=True)


async def retry_message(
    database: SqlClient, user_id: str, chat_id: str, message_id: str
) -> Optional[WhatsAppMessageResponse]:
    """Send a failed message again; returns None when there is no such failed message."""
    message = await asyncio.to_thread(whatsapp_repo.get_whatsapp_message, database, user_id, chat_id, message_id)
    if not message or message.status != "failed":
        return None
    outgoing = message
    if message.media and message.media.has_data:
        data_uri = await asyncio.to_thread(
            whatsapp_repo.get_whatsapp_media_data, database, user_id, chat_id, message_id
        )
        outgoing = message.model_copy(update={"media": message.media.model_copy(update={"url": data_uri})})
    status = await send_to_worker(database, user_id, outgoing)
    await whatsapp_ws_manager.broadcast_to_user(
        user_id, {"type": "receipt_update", "chatId": chat_id, "messageIds": [message_id], "status": status}
    )
    return message.model_copy(update={"status": status})


async def react_to_message(database: SqlClient, user_id: str, chat_id: str, message_id: str, emoji: str) -> bool:
    """React as the user; returns False when the message does not exist."""
    message = await asyncio.to_thread(
        whatsapp_repo.add_message_reaction, database, user_id, chat_id, message_id, emoji
    )
    if not message:
        return False
    if chat_id != "eve":
        sender_id = "" if message.is_from_me or message.is_eve else message.sender_id
        try:
            await worker_client.react(user_id, chat_id, message_id, sender_id, emoji)
        except worker_client.WorkerError as error:
            logger.warning("Reaction was not delivered to WhatsApp: %s", error)
    await whatsapp_ws_manager.broadcast_to_user(
        user_id,
        {"type": "message_reaction", "chat_id": chat_id, "message_id": message_id, "emoji": emoji, "sender": "me"},
    )
    return True


def _update_chat_sync(
    database: SqlClient, user_id: str, chat_id: str, columns: dict[str, Any]
) -> Optional[WhatsAppChatResponse]:
    with database.batch_transaction(user_id):
        whatsapp_repo.update_whatsapp_chat(database, user_id, chat_id, columns)
        return whatsapp_repo.get_whatsapp_chat(database, user_id, chat_id)


async def update_chat(
    database: SqlClient, user_id: str, chat_id: str, changes: dict[str, Any]
) -> Optional[WhatsAppChatResponse]:
    """Pin, mute, archive or change Eve's auto-reply; returns None when the chat does not exist."""
    columns = {"is_pinned" if key == "pinned" else key: value for key, value in changes.items()}
    chat = await asyncio.to_thread(_update_chat_sync, database, user_id, chat_id, columns)
    if chat:
        await whatsapp_ws_manager.broadcast_to_user(
            user_id, {"type": "chat_updated", "chat_id": chat_id, "changes": changes}
        )
    return chat
