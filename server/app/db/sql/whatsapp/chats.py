"""SQL for WhatsApp chats."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime
from typing import Any

from sqlalchemy import delete, or_, select, tuple_, update
from sqlalchemy.orm import Session

from app.db.sql._shared import json_safe
from app.db.sql.whatsapp._shared import NO_ACTIVITY, as_utc, insert_new, message_preview
from app.models import WhatsAppChat, WhatsAppMessage

EVE_CHAT_ID = "eve"
# What the linked phone knows better than Stride; everything else on a chat belongs to Stride.
_SYNCED_FIELDS = ("name", "phone_number", "avatar_url", "is_group", "participants", "description")


def _last_message(chat: WhatsAppChat) -> dict[str, Any] | None:
    if not chat.last_message:
        return None
    return {"timestamp": as_utc(chat.updated_at), **message_preview(chat.last_message), "chat_id": chat.id}


def _chat_to_dict(chat: WhatsAppChat) -> dict[str, Any]:
    return {
        "id": chat.id,
        "name": chat.name,
        "phone_number": chat.phone_number,
        "avatar_url": chat.avatar_url,
        "is_group": chat.is_group,
        "is_eve": chat.id == EVE_CHAT_ID,
        "participants": chat.participants or [],
        "description": chat.description,
        "unread_count": chat.unread_count,
        "pinned": chat.is_pinned,
        "is_muted": chat.is_muted,
        "is_archived": chat.is_archived,
        "eve_auto_reply": chat.eve_auto_reply,
        "last_message": _last_message(chat),
        "updated_at": as_utc(chat.updated_at),
    }


def _owned(user_id: str, chat_id: str):
    return WhatsAppChat.user_id == user_id, WhatsAppChat.id == chat_id


def list_chats(
    session: Session, user_id: str, limit: int | None, after: tuple[bool, datetime, str] | None = None
) -> list[dict[str, Any]]:
    """Pinned chats first, then by last activity. ``after`` is the position of the last chat already seen."""
    position = tuple_(WhatsAppChat.is_pinned, WhatsAppChat.updated_at, WhatsAppChat.id)
    statement = (
        select(WhatsAppChat)
        .where(
            WhatsAppChat.user_id == user_id,
            or_(
                WhatsAppChat.cleared_at.is_(None),
                WhatsAppChat.updated_at > WhatsAppChat.cleared_at,
                WhatsAppChat.id == EVE_CHAT_ID,
            ),
        )
        .order_by(WhatsAppChat.is_pinned.desc(), WhatsAppChat.updated_at.desc(), WhatsAppChat.id.desc())
        .limit(limit)
    )
    if after:
        statement = statement.where(position < after)
    return [_chat_to_dict(chat) for chat in session.scalars(statement)]


def get_chats(session: Session, user_id: str, chat_ids: Iterable[str]) -> dict[str, dict[str, Any]]:
    statement = select(WhatsAppChat).where(WhatsAppChat.user_id == user_id, WhatsAppChat.id.in_(list(chat_ids)))
    return {chat.id: _chat_to_dict(chat) for chat in session.scalars(statement)}


def ensure_chat(session: Session, user_id: str, chat_id: str, **values: Any) -> bool:
    """Create the chat unless it exists; returns whether it was created."""
    row = {"name": chat_id, "updated_at": NO_ACTIVITY, **values, "user_id": user_id, "id": chat_id}
    return bool(insert_new(session, WhatsAppChat, [row]))


def update_chat(session: Session, user_id: str, chat_id: str, values: dict[str, Any]) -> bool:
    if not values:
        return False
    return session.execute(update(WhatsAppChat).where(*_owned(user_id, chat_id)).values(**values)).rowcount > 0


def set_unread(session: Session, user_id: str, chat_id: str, count: int) -> bool:
    """Returns whether the count changed."""
    statement = update(WhatsAppChat).where(*_owned(user_id, chat_id), WhatsAppChat.unread_count != count)
    return session.execute(statement.values(unread_count=count)).rowcount > 0


def sync_chats(session: Session, user_id: str, chats: list[dict[str, Any]]) -> int:
    """Create missing chats and refresh changed details; returns how many chats changed.

    ``unread_count`` is only applied when present: it must come from a real history sync.
    """
    incoming = {chat["id"]: chat for chat in chats}
    new_rows = [
        {
            "user_id": user_id,
            "unread_count": 0,
            "updated_at": NO_ACTIVITY,
            **{field: chat.get(field) for field in _SYNCED_FIELDS},
            "is_group": bool(chat.get("is_group")),
            **({"unread_count": chat["unread_count"]} if "unread_count" in chat else {}),
            "id": chat_id,
        }
        for chat_id, chat in incoming.items()
    ]
    stored = {
        chat.id: chat
        for chat in session.scalars(
            select(WhatsAppChat).where(WhatsAppChat.user_id == user_id, WhatsAppChat.id.in_(incoming))
        )
    }
    created = insert_new(session, WhatsAppChat, [row for row in new_rows if row["id"] not in stored])
    for chat_id, chat in stored.items():
        for field in (*_SYNCED_FIELDS, "unread_count"):
            value = incoming[chat_id].get(field)
            if value not in (None, []) and value != getattr(chat, field):
                setattr(chat, field, value)
    changed = len(session.dirty)
    session.flush()
    return len(created) + changed


def clear_chat(session: Session, user_id: str, chat_id: str, now: datetime) -> bool:
    """Remove a chat's messages and hide it until a newer message arrives."""
    session.execute(delete(WhatsAppMessage).where(WhatsAppMessage.user_id == user_id, WhatsAppMessage.chat_id == chat_id))
    return update_chat(session, user_id, chat_id, {"cleared_at": now, "last_message": None, "unread_count": 0})


def delete_user_data(session: Session, user_id: str) -> None:
    session.execute(delete(WhatsAppMessage).where(WhatsAppMessage.user_id == user_id))
    session.execute(delete(WhatsAppChat).where(WhatsAppChat.user_id == user_id))


def note_new_messages(session: Session, user_id: str, chat_id: str, newest: dict[str, Any], unread: int | None) -> None:
    """Move the chat to its newest message. ``unread`` is added to the count; None marks the chat as read."""
    counts = {} if unread == 0 else {"unread_count": 0 if unread is None else WhatsAppChat.unread_count + unread}
    if counts:
        update_chat(session, user_id, chat_id, counts)
    session.execute(
        update(WhatsAppChat)
        .where(*_owned(user_id, chat_id), WhatsAppChat.updated_at <= newest["timestamp"])
        .values(last_message=json_safe(message_preview(newest)), updated_at=newest["timestamp"])
    )


def cleared_times(session: Session, user_id: str, chat_ids: Iterable[str]) -> dict[str, datetime]:
    statement = select(WhatsAppChat.id, WhatsAppChat.cleared_at).where(
        WhatsAppChat.user_id == user_id, WhatsAppChat.id.in_(list(chat_ids)), WhatsAppChat.cleared_at.is_not(None)
    )
    return {chat_id: as_utc(cleared_at) for chat_id, cleared_at in session.execute(statement)}
