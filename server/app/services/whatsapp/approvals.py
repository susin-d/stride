"""The user's say over what Eve sends.

Eve has no way to send a WhatsApp message to a contact. She can only leave a request here;
the message goes out when the signed-in user approves that exact text through the API.
"""

import asyncio
import re
from datetime import datetime, timezone
from typing import List, Optional

from app.core.whatsapp_ws_manager import whatsapp_ws_manager
from app.db import SqlClient
from app.repositories import whatsapp as whatsapp_repo
from app.schemas.whatsapp import WhatsAppApprovalResponse, WhatsAppMessageResponse
from app.services.whatsapp.mapping import PHONE_SUFFIX
from app.services.whatsapp.outbound import new_message_id, store_and_send

_CHAT_ID = re.compile(r"\d[\d-]*@(s\.whatsapp\.net|g\.us|lid)")
_PHONE_NUMBER = re.compile(r"\d{7,15}")


class InvalidRequestError(ValueError):
    """Eve asked for something that could never be sent."""


def _recipient(chat_id: str) -> str:
    """The chat's id, also when only a phone number was given."""
    chat_id = chat_id.strip()
    if _CHAT_ID.fullmatch(chat_id):
        return chat_id
    digits = re.sub(r"[\s().+-]", "", chat_id)
    if not _PHONE_NUMBER.fullmatch(digits):
        raise InvalidRequestError("Give the chat's id from list_whatsapp_chats, or a phone number with country code.")
    return digits + PHONE_SUFFIX


def request_message(
    database: SqlClient, user_id: str, chat_id: str, content: str, as_eve: bool = False
) -> WhatsAppApprovalResponse:
    """Ask the user to approve a message. Nothing is sent."""
    if not content.strip():
        raise InvalidRequestError("The message is empty.")
    return whatsapp_repo.add_whatsapp_approval(database, user_id, _recipient(chat_id), content.strip(), as_eve)


async def announce(user_id: str) -> None:
    """Tell the user's open tabs that the waiting messages changed."""
    await whatsapp_ws_manager.broadcast_to_user(user_id, {"type": "approvals_changed"})


async def list_waiting(database: SqlClient, user_id: str) -> List[WhatsAppApprovalResponse]:
    return await asyncio.to_thread(whatsapp_repo.list_whatsapp_approvals, database, user_id)


def _to_message(approval: WhatsAppApprovalResponse) -> WhatsAppMessageResponse:
    sender = (
        {"sender_id": "eve", "sender_name": "Eve AI", "is_from_me": False, "is_eve": True}
        if approval.as_eve
        else {"sender_id": "me", "sender_name": "Me", "is_from_me": True}
    )
    return WhatsAppMessageResponse(
        id=new_message_id(),
        chat_id=approval.chat_id,
        content=approval.content,
        timestamp=datetime.now(timezone.utc),
        status="pending",
        **sender,
    )


async def approve(database: SqlClient, user_id: str, approval_id: str) -> Optional[WhatsAppMessageResponse]:
    """Send a waiting message; returns None when it is no longer waiting."""
    approval = await asyncio.to_thread(whatsapp_repo.take_whatsapp_approval, database, user_id, approval_id)
    if not approval:
        return None
    await announce(user_id)
    return await store_and_send(database, user_id, _to_message(approval))


async def discard(database: SqlClient, user_id: str, approval_id: str) -> bool:
    """Drop a waiting message; returns False when it is no longer waiting."""
    approval = await asyncio.to_thread(whatsapp_repo.take_whatsapp_approval, database, user_id, approval_id)
    if approval:
        await announce(user_id)
    return approval is not None
