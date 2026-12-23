"""Delivers messages to WhatsApp and records what really happened to them."""

import asyncio
import logging
import secrets
from typing import Any

from app.core.whatsapp_ws_manager import whatsapp_ws_manager
from app.db import SqlClient
from app.repositories import whatsapp as whatsapp_repo
from app.schemas.whatsapp import WhatsAppMessageResponse
from app.services.whatsapp import worker_client

logger = logging.getLogger(__name__)


def new_message_id() -> str:
    """An id in WhatsApp's own format. Choosing it here lets receipts find the message,
    and sending it again after a timeout does not deliver it twice."""
    return "3EB0" + secrets.token_hex(9).upper()


async def _worker_payload(database: SqlClient, user_id: str, message: WhatsAppMessageResponse) -> dict[str, Any]:
    payload: dict[str, Any] = {"messageId": message.id, "content": message.content}
    media = message.media
    if media and (media.url or "").startswith("data:"):
        payload["media"] = {"type": media.type, "dataUri": media.url, "mimeType": media.mimetype, "filename": media.filename}
    if message.reply_to_message_id:
        quoted = await asyncio.to_thread(
            whatsapp_repo.get_whatsapp_message, database, user_id, message.chat_id, message.reply_to_message_id
        )
        if quoted:
            payload["quoted"] = {
                "messageId": quoted.id,
                # Empty means the user's own message; the worker knows their id.
                "senderId": "" if quoted.is_from_me or quoted.is_eve else quoted.sender_id,
                "content": quoted.content,
            }
    return payload


async def send_to_worker(database: SqlClient, user_id: str, message: WhatsAppMessageResponse) -> str:
    """Send a stored message; returns and stores its new status, ``sent`` or ``failed``."""
    try:
        payload = await _worker_payload(database, user_id, message)
        await worker_client.send_message(user_id, message.chat_id, payload)
        status = "sent"
    except worker_client.WorkerError as error:
        logger.warning("Could not send WhatsApp message %s: %s", message.id, error)
        status = "failed"
    await asyncio.to_thread(
        whatsapp_repo.update_message_status, database, user_id, message.chat_id, [message.id], status
    )
    return status


async def store_and_send(
    database: SqlClient, user_id: str, message: WhatsAppMessageResponse
) -> WhatsAppMessageResponse:
    """Save a new outgoing message, deliver it unless it belongs to Eve's own chat, and tell open tabs."""
    is_external = message.chat_id != "eve"
    if is_external:
        message = message.model_copy(update={"status": "pending"})
    await asyncio.to_thread(whatsapp_repo.save_whatsapp_message, database, user_id, message.chat_id, message)
    if is_external:
        message = message.model_copy(update={"status": await send_to_worker(database, user_id, message)})
    message = whatsapp_repo.without_media_file(message)
    await whatsapp_ws_manager.broadcast_to_user(
        user_id, {"type": "new_message", "message": message.model_dump(mode="json")}
    )
    return message
