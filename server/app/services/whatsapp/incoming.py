"""Handles events the WhatsApp worker reports through its webhook."""

import asyncio
import logging
from typing import Any, NamedTuple, Optional

from app.core.whatsapp_ws_manager import whatsapp_ws_manager
from app.db import SqlClient
from app.repositories import whatsapp as whatsapp_repo
from app.schemas.whatsapp import WhatsAppMessageResponse
from app.services.whatsapp.auto_schedule import process_message_for_scheduling
from app.services.whatsapp.mapping import PHONE_SUFFIX, is_group_chat, parse_message, pick_chat_name
from app.services.whatsapp.session import store_chats
from app.services.whatsapp_trigger import should_eve_reply

logger = logging.getLogger(__name__)


class NewMessage(NamedTuple):
    """A message seen for the first time, still to be looked at by Eve."""

    user_id: str
    message: WhatsAppMessageResponse
    chat_name: str
    is_group: bool


async def _on_qr(payload: dict, _: SqlClient) -> dict:
    if payload.get("userId") and payload.get("qrCode"):
        event = {
            "type": "qr_update",
            "status": "qr_ready",
            "qr_code": payload["qrCode"],
            "pairing_code": payload.get("pairingCode"),
        }
        await whatsapp_ws_manager.broadcast_to_user(payload["userId"], event)
    return {"status": "qr_broadcasted"}


async def _on_status(payload: dict, database: SqlClient) -> dict:
    if user_id := payload.get("userId"):
        state = {
            "connected": bool(payload.get("connected", False)),
            "phone_number": payload.get("phoneNumber") or None,
            "push_name": payload.get("pushName") or None,
        }
        await asyncio.to_thread(whatsapp_repo.save_whatsapp_session, database, user_id, **state)
        await whatsapp_ws_manager.broadcast_to_user(user_id, {"type": "status_update", **state})
    return {"status": "status_updated"}


async def _on_reaction(payload: dict, database: SqlClient) -> dict:
    user_id, chat_id, message_id = payload.get("userId"), payload.get("chatId"), payload.get("messageId")
    if user_id and chat_id and message_id:
        # A reaction from the user's phone replaces the one they made in Stride.
        sender_id = "me" if payload.get("isFromMe") else payload.get("senderId") or "other"
        sender_name, emoji = payload.get("senderName"), payload.get("emoji") or ""
        await asyncio.to_thread(
            whatsapp_repo.add_message_reaction, database, user_id, chat_id, message_id, emoji, sender_id, sender_name
        )
        event = {
            "type": "message_reaction",
            "chatId": chat_id,
            "messageId": message_id,
            "senderId": sender_id,
            "senderName": sender_name,
            "emoji": emoji,
        }
        await whatsapp_ws_manager.broadcast_to_user(user_id, event)
    return {"status": "reaction_updated"}


async def _on_receipt(payload: dict, database: SqlClient) -> dict:
    user_id, chat_id, message_ids = payload.get("userId"), payload.get("chatId"), payload.get("messageIds") or []
    status = payload.get("status", "delivered")
    if user_id and chat_id and message_ids:
        changed = await asyncio.to_thread(
            whatsapp_repo.update_message_status, database, user_id, chat_id, message_ids, status
        )
        if changed:
            event = {
                "type": "receipt_update",
                "chatId": chat_id,
                "messageIds": message_ids,
                "status": status,
                "timestamp": payload.get("timestamp"),
            }
            await whatsapp_ws_manager.broadcast_to_user(user_id, event)
    return {"status": "receipt_updated"}


async def _on_chat_read(payload: dict, database: SqlClient) -> dict:
    """The user read the chat on their phone."""
    user_id, chat_id = payload.get("userId"), payload.get("chatId")
    if user_id and chat_id and await asyncio.to_thread(whatsapp_repo.mark_chat_as_read, database, user_id, chat_id):
        await whatsapp_ws_manager.broadcast_to_user(user_id, {"type": "chat_read", "chat_id": chat_id})
    return {"status": "chat_read"}


def _store_history(database: SqlClient, user_id: str, payload: dict) -> bool:
    """Returns whether anything in the chat list changed."""
    chats = [chat for chat in payload.get("chats") or [] if chat.get("id")]
    messages = [
        parse_message(data, data["chatId"]) for data in payload.get("messages") or [] if data.get("chatId")
    ]
    listed = {chat["id"] for chat in chats}
    chats += [{"id": chat_id} for chat_id in {message.chat_id for message in messages} - listed]
    changed = store_chats(database, user_id, chats, with_unread=not payload.get("detailsOnly"))
    added = whatsapp_repo.save_whatsapp_messages(database, user_id, messages, count_unread=False)
    return bool(changed or added)


async def _on_history(payload: dict, database: SqlClient) -> dict:
    user_id, chats, messages = payload.get("userId"), payload.get("chats") or [], payload.get("messages") or []
    # Only report real changes: every report makes open pages load the list again.
    if user_id and await asyncio.to_thread(_store_history, database, user_id, payload):
        await whatsapp_ws_manager.broadcast_to_user(user_id, {"type": "chats_synced", "count": len(chats)})
    return {"status": "synced", "chats": len(chats), "messages": len(messages)}


def _store_message(database: SqlClient, payload: dict) -> Optional[NewMessage]:
    """Returns None when the message was already stored, for example by an earlier delivery attempt."""
    user_id, chat_id = payload["userId"], payload["chatId"]
    message = parse_message(payload, chat_id)
    is_group = is_group_chat(chat_id, payload.get("isGroup"))
    stored_name = whatsapp_repo.get_whatsapp_chat_names(database, user_id, [chat_id]).get(chat_id)
    contact_name = None if is_group or message.is_from_me else message.sender_name
    name = pick_chat_name(chat_id, is_group, payload.get("chatName"), stored_name, contact_name)
    if name != stored_name:
        phone_number = chat_id.removesuffix(PHONE_SUFFIX) if chat_id.endswith(PHONE_SUFFIX) else None
        whatsapp_repo.sync_whatsapp_chats(
            database, user_id, [{"id": chat_id, "name": name, "is_group": is_group, "phone_number": phone_number}]
        )
    if not whatsapp_repo.save_whatsapp_message(database, user_id, chat_id, message):
        return None
    return NewMessage(user_id, message, name, is_group)


_HANDLERS = {
    "qr_update": _on_qr,
    "status_update": _on_status,
    "message_reaction": _on_reaction,
    "receipt_update": _on_receipt,
    "chat_read": _on_chat_read,
    "history_sync": _on_history,
}


async def handle_event(database: SqlClient, payload: dict[str, Any]) -> tuple[dict, Optional[NewMessage]]:
    """Store and broadcast one event; returns the answer for the worker and the message to follow up on."""
    if handler := _HANDLERS.get(payload.get("type")):
        return await handler(payload, database), None
    if not payload.get("userId") or not payload.get("chatId"):
        return {"status": "ignored", "reason": "missing user or chat id"}, None

    new = await asyncio.to_thread(_store_message, database, payload)
    if not new:
        return {"status": "duplicate"}, None
    public = whatsapp_repo.without_media_file(new.message)
    await whatsapp_ws_manager.broadcast_to_user(
        new.user_id, {"type": "new_message", "message": public.model_dump(mode="json")}
    )
    return {"status": "processed"}, new


async def follow_up(database: SqlClient, new: NewMessage) -> None:
    """Eve's part of a new message: answer when mentioned, and pick out things to schedule.

    Takes as long as the AI does, so it runs after the worker got its answer.
    """
    from app.services.whatsapp import WhatsAppService

    message = new.message
    user_settings = await asyncio.to_thread(whatsapp_repo.get_whatsapp_settings, database, new.user_id)
    # Hard limit: Eve replies only when explicitly mentioned with @eve
    # (or in her own assistant chat). Keywords must never widen this.
    if should_eve_reply(
        message.chat_id,
        message.content,
        user_settings,
        sender_id=message.sender_id,
        sender_name=message.sender_name or "",
        is_from_me=message.is_from_me,
    ):
        logger.info("Eve was mentioned in WhatsApp chat %s", message.chat_id)
        await WhatsAppService._handle_eve_response(
            database, new.user_id, message.chat_id, message.content, from_owner=message.is_from_me
        )

    await process_message_for_scheduling(
        database=database,
        user_id=new.user_id,
        chat_id=message.chat_id,
        chat_name=new.chat_name,
        sender_name=message.sender_name or "Contact",
        content=message.content,
        is_from_me=message.is_from_me,
        is_group=new.is_group,
        sender_id=message.sender_id,
    )
