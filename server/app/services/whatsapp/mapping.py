"""Turns the worker's JSON into Stride's chats and messages."""

import re
from datetime import datetime, timezone
from typing import Any, Optional
from uuid import uuid4

from app.schemas.whatsapp import WhatsAppMediaAttachment, WhatsAppMessageResponse

GROUP_SUFFIX = "@g.us"
PHONE_SUFFIX = "@s.whatsapp.net"
UNNAMED_GROUP = "Group conversation"
_PLACEHOLDER_NAMES = {"", "Contact", "You", UNNAMED_GROUP}
_PHONE_NUMBER = re.compile(r"\+?\d+")


def is_group_chat(chat_id: str, flag: Any = False) -> bool:
    return bool(flag) or chat_id.endswith(GROUP_SUFFIX)


def pick_chat_name(chat_id: str, is_group: bool, *candidates: Optional[str]) -> str:
    """The first real name; otherwise a generic group name or the phone number."""
    for candidate in candidates:
        if candidate and candidate not in _PLACEHOLDER_NAMES and candidate != chat_id and not _PHONE_NUMBER.fullmatch(candidate):
            return candidate
    if is_group:
        return UNNAMED_GROUP
    bare_id = chat_id.split("@")[0]
    return f"+{bare_id}" if bare_id.isdigit() else bare_id


def _parse_time(value: Any) -> datetime:
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            pass
    return datetime.now(timezone.utc)


def _parse_media(media: Optional[dict[str, Any]]) -> Optional[WhatsAppMediaAttachment]:
    if not media:
        return None
    return WhatsAppMediaAttachment(
        **{key: media[key] for key in ("type", "url", "thumbnail_base64", "filename", "duration_seconds") if media.get(key)},
        mimetype=media.get("mime_type") or media.get("mimetype"),
        file_size_bytes=media.get("file_size") or media.get("file_size_bytes"),
    )


def parse_message(data: dict[str, Any], chat_id: str) -> WhatsAppMessageResponse:
    """Read a message from a webhook, a history sync or the worker's message list."""
    return WhatsAppMessageResponse(
        id=data.get("messageId") or data.get("id") or f"msg-{uuid4().hex[:12]}",
        chat_id=chat_id,
        sender_id=data.get("senderId") or "",
        sender_name=data.get("senderName") or "Contact",
        is_from_me=bool(data.get("isFromMe", False)),
        is_forwarded=bool(data.get("isForwarded", False)),
        content=data.get("content") or "",
        media=_parse_media(data.get("media")),
        reply_to_message_id=data.get("replyToMessageId") or None,
        reactions=data.get("reactions") or [],
        sender_avatar_url=data.get("senderAvatarUrl") or None,
        timestamp=_parse_time(data.get("timestamp")),
        status=data.get("status") or "delivered",
    )


def parse_chat(data: dict[str, Any], stored_name: Optional[str], with_unread: bool) -> dict[str, Any]:
    """Read a chat's details. The unread count is only trusted in a real history sync."""
    chat_id = data["id"]
    is_group = is_group_chat(chat_id, data.get("isGroup"))
    return {
        "id": chat_id,
        "name": pick_chat_name(chat_id, is_group, data.get("name"), stored_name),
        "phone_number": data.get("phoneNumber") or None,
        "avatar_url": data.get("avatarUrl") or None,
        "is_group": is_group,
        "participants": data.get("participants") or [],
        "description": data.get("description") or None,
        **({"unread_count": int(data.get("unreadCount") or 0)} if with_unread else {}),
    }
