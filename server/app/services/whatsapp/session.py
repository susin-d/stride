"""WhatsApp pairing, connection status and contact sync."""

import asyncio
import logging
import time
from datetime import datetime, timezone
from typing import Optional
from uuid import uuid4

from app.core.whatsapp_ws_manager import whatsapp_ws_manager
from app.db import SqlClient
from app.repositories import whatsapp as whatsapp_repo
from app.schemas.whatsapp import (
    WhatsAppMessageResponse,
    WhatsAppPairResponse,
    WhatsAppStatusResponse,
)
from app.services.whatsapp import worker_client
from app.services.whatsapp.mapping import parse_chat

logger = logging.getLogger(__name__)

_CONTACT_SYNC_INTERVAL_S = 60
_last_contact_sync: dict[str, float] = {}


async def get_status(database: SqlClient, user_id: str) -> WhatsAppStatusResponse:
    """The worker knows whether the account is linked; the saved status is used while it is unreachable."""
    saved = await asyncio.to_thread(whatsapp_repo.get_whatsapp_status, database, user_id)
    try:
        live = await worker_client.fetch_status(user_id)
    except worker_client.WorkerError as error:
        logger.debug("Using the saved WhatsApp status: %s", error)
        return saved
    connected = bool(live.get("connected"))
    current = {
        "connected": connected,
        "phone_number": (live.get("phoneNumber") or saved.phone_number) if connected else None,
        "push_name": (live.get("pushName") or saved.push_name) if connected else None,
    }
    if current != saved.model_dump(include=set(current)):
        await asyncio.to_thread(whatsapp_repo.save_whatsapp_session, database, user_id, **current)
    return saved.model_copy(
        update={**current, "platform": "whatsmeow", "last_sync_at": datetime.now(timezone.utc) if connected else saved.last_sync_at}
    )


async def initiate_pairing(user_id: str, phone_number: Optional[str] = None) -> WhatsAppPairResponse:
    try:
        data = await worker_client.request_pairing(user_id, phone_number)
    except worker_client.WorkerError as error:
        logger.warning("WhatsApp pairing failed: %s", error)
        data = {}
    if data.get("connected"):
        return WhatsAppPairResponse(status="connected", message="WhatsApp is already linked.")

    qr_code, pairing_code = data.get("qrCode") or None, data.get("pairingCode") or None
    status = "qr_ready" if qr_code or pairing_code else "waiting"
    if status == "qr_ready":
        await whatsapp_ws_manager.broadcast_to_user(
            user_id, {"type": "qr_update", "status": status, "qr_code": qr_code, "pairing_code": pairing_code}
        )
        message = "Scan the QR code with your phone or enter the pairing code."
    elif phone_number:
        message = "WhatsApp did not give a pairing code. Check the number and try again in a moment."
    else:
        message = "Connecting to WhatsApp gateway..."
    return WhatsAppPairResponse(status=status, qr_code=qr_code, pairing_code=pairing_code, message=message)


def ensure_eve_chat(database: SqlClient, user_id: str) -> bool:
    """Create the user's chat with Eve once; returns whether it was missing."""
    created = whatsapp_repo.create_whatsapp_chat(
        database,
        user_id,
        "eve",
        name="Eve AI Assistant",
        phone_number="eve@stride.app",
        is_pinned=True,
        eve_auto_reply=True,
    )
    if created:
        welcome = WhatsAppMessageResponse(
            id=f"msg-{uuid4().hex[:10]}",
            chat_id="eve",
            sender_id="eve",
            sender_name="Eve AI",
            is_eve=True,
            content="Hello! I'm Eve, your Stride AI assistant on WhatsApp. You can ask me questions, have me manage your workspace, draft replies, or message your contacts.",
            status="read",
        )
        whatsapp_repo.save_whatsapp_message(database, user_id, "eve", welcome)
    return created


async def disconnect(database: SqlClient, user_id: str) -> dict:
    """Unlink the account. Raises WorkerError when the worker cannot do it, so it is never only hidden."""
    await worker_client.disconnect(user_id)
    await asyncio.to_thread(whatsapp_repo.clear_whatsapp_session, database, user_id)
    await whatsapp_ws_manager.broadcast_to_user(user_id, {"type": "connection_state", "connected": False})
    return {"status": "disconnected"}


async def sync_contacts(database: SqlClient, user_id: str) -> None:
    """Refresh chat names and pictures from the worker, at most once a minute per user."""
    now = time.monotonic()
    if now - _last_contact_sync.get(user_id, -_CONTACT_SYNC_INTERVAL_S) < _CONTACT_SYNC_INTERVAL_S:
        return
    _last_contact_sync[user_id] = now
    try:
        found = [chat for chat in await worker_client.fetch_chats(user_id) if chat.get("id")]
    except worker_client.WorkerError as error:
        logger.debug("Contact sync skipped: %s", error)
        return
    if await asyncio.to_thread(store_chats, database, user_id, found, False):
        await whatsapp_ws_manager.broadcast_to_user(user_id, {"type": "chats_synced", "count": len(found)})


def store_chats(database: SqlClient, user_id: str, found: list[dict], with_unread: bool) -> int:
    """Save chats reported by the worker; returns how many changed."""
    names = whatsapp_repo.get_whatsapp_chat_names(database, user_id, [chat["id"] for chat in found])
    chats = [parse_chat(chat, names.get(chat["id"]), with_unread) for chat in found]
    return whatsapp_repo.sync_whatsapp_chats(database, user_id, chats)
