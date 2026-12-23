"""SQL for WhatsApp messages."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import and_, or_, select, update
from sqlalchemy.orm import Session, undefer

from app.db.sql._shared import json_safe
from app.db.sql.whatsapp._shared import as_utc, insert_new, message_preview, split_media
from app.db.sql.whatsapp.chats import cleared_times, note_new_messages, update_chat
from app.models import WhatsAppChat, WhatsAppMessage

# A message only moves forward; a late "delivered" receipt must not undo "read".
_STATUS_ORDER = ("pending", "failed", "sent", "delivered", "read")
_JID_SUFFIXES = ("", "@g.us", "@s.whatsapp.net", "@lid")


def _message_to_dict(message: WhatsAppMessage) -> dict[str, Any]:
    # Messages stored before media_data existed still carry the file inside media.
    media, _ = split_media(message.media)
    return {
        "id": message.id,
        "chat_id": message.chat_id,
        "sender_id": message.sender_id,
        "sender_name": message.sender_name,
        "is_from_me": message.is_from_me,
        "is_eve": message.is_eve,
        "content": message.content,
        "timestamp": as_utc(message.timestamp),
        "status": message.status,
        "media": media,
        "reply_to_message_id": message.reply_to_message_id,
        "reactions": message.reactions or [],
        "is_forwarded": message.is_forwarded,
        "is_starred": message.is_starred,
        "is_pinned": message.is_pinned,
        "sender_avatar_url": message.sender_avatar_url,
    }


def _same_chat(chat_id: str):
    """Match a chat however its id was written: bare number, phone, group or linked id."""
    bare_id = chat_id.split("@")[0]
    return WhatsAppMessage.chat_id.in_({chat_id, *(bare_id + suffix for suffix in _JID_SUFFIXES)})


def _visible(user_id: str):
    return WhatsAppMessage.user_id == user_id, WhatsAppMessage.deleted.is_(False)


def _one(user_id: str, chat_id: str, message_id: str):
    return *_visible(user_id), WhatsAppMessage.id == message_id, _same_chat(chat_id)


def _to_row(user_id: str, message: dict[str, Any]) -> dict[str, Any]:
    media, media_data = split_media(message.get("media"))
    return {
        "user_id": user_id,
        "id": message["id"],
        "chat_id": message["chat_id"],
        "sender_id": message.get("sender_id") or "",
        "sender_name": message.get("sender_name"),
        "is_from_me": bool(message.get("is_from_me")),
        "is_eve": bool(message.get("is_eve")),
        "content": message.get("content") or "",
        "timestamp": as_utc(message["timestamp"]).astimezone(timezone.utc),
        "status": message.get("status") or "delivered",
        "media": json_safe(media),
        "media_data": media_data,
        "reply_to_message_id": message.get("reply_to_message_id"),
        "reactions": json_safe(message.get("reactions") or []),
        "is_forwarded": bool(message.get("is_forwarded")),
        "sender_avatar_url": message.get("sender_avatar_url"),
    }


def _unread_change(rows: list[dict[str, Any]]) -> int | None:
    """How new messages affect the unread count; None means the user has answered, so all is read."""
    if max(rows, key=lambda row: row["timestamp"])["is_from_me"]:
        return None
    return sum(not row["is_from_me"] and not row["is_eve"] for row in rows)


def _add_missing_files(session: Session, user_id: str, messages: list[dict[str, Any]]) -> None:
    """The worker's message list has no files, so a message can be stored before its file arrives."""
    for message in messages:
        media, media_data = split_media(message.get("media"))
        if media_data:
            statement = update(WhatsAppMessage).where(
                *_visible(user_id), WhatsAppMessage.id == message["id"], WhatsAppMessage.media_data.is_(None)
            )
            session.execute(statement.values(media=json_safe(media), media_data=media_data))


def add_messages(session: Session, user_id: str, messages: list[dict[str, Any]], count_unread: bool = True) -> set[str]:
    """Store messages that are not known yet and move their chats forward; returns the new ids.

    Sending the same message twice is harmless: the second time it is not new.
    """
    ids = {message["id"] for message in messages}
    known_files = select(WhatsAppMessage.id, WhatsAppMessage.media_data.is_not(None)).where(
        WhatsAppMessage.user_id == user_id, WhatsAppMessage.id.in_(ids)
    )
    known = {message_id: has_file for message_id, has_file in session.execute(known_files)}
    _add_missing_files(session, user_id, [message for message in messages if known.get(message["id"]) is False])
    rows = {message["id"]: _to_row(user_id, message) for message in messages if message["id"] not in known}
    if not rows:
        return set()
    cleared = cleared_times(session, user_id, {row["chat_id"] for row in rows.values()})
    wanted = [
        row for row in rows.values() if row["chat_id"] not in cleared or row["timestamp"] > cleared[row["chat_id"]]
    ]
    added = insert_new(session, WhatsAppMessage, wanted)
    by_chat: dict[str, list[dict[str, Any]]] = {}
    for row in wanted:
        if row["id"] in added:
            by_chat.setdefault(row["chat_id"], []).append(row)
    for chat_id, new_rows in by_chat.items():
        newest = max(new_rows, key=lambda row: row["timestamp"])
        note_new_messages(session, user_id, chat_id, newest, _unread_change(new_rows) if count_unread else 0)
    return added


def list_messages(
    session: Session, user_id: str, chat_id: str, limit: int, before: tuple[datetime, str | None] | None = None
) -> list[dict[str, Any]]:
    """The newest messages (before a position) in chronological order."""
    statement = select(WhatsAppMessage).where(*_visible(user_id), _same_chat(chat_id))
    if before:
        timestamp, message_id = before
        older = WhatsAppMessage.timestamp < timestamp
        if message_id:
            # WhatsApp times have whole seconds, so several messages can share the boundary.
            older = or_(older, and_(WhatsAppMessage.timestamp == timestamp, WhatsAppMessage.id < message_id))
        statement = statement.where(older)
    statement = statement.order_by(WhatsAppMessage.timestamp.desc(), WhatsAppMessage.id.desc()).limit(limit)
    return [_message_to_dict(message) for message in reversed(session.scalars(statement).all())]


def get_message(session: Session, user_id: str, chat_id: str, message_id: str) -> dict[str, Any] | None:
    message = session.scalar(select(WhatsAppMessage).where(*_one(user_id, chat_id, message_id)))
    return _message_to_dict(message) if message else None


def load_media_data(session: Session, user_id: str, chat_id: str, message_id: str) -> str | None:
    """The attachment as a data URI."""
    statement = select(WhatsAppMessage).where(*_one(user_id, chat_id, message_id)).options(undefer(WhatsAppMessage.media_data))
    message = session.scalar(statement)
    if not message:
        return None
    return message.media_data or split_media(message.media)[1]


def update_message(session: Session, user_id: str, chat_id: str, message_id: str, values: dict[str, Any]) -> bool:
    statement = update(WhatsAppMessage).where(*_one(user_id, chat_id, message_id)).values(**values)
    return session.execute(statement).rowcount > 0


def raise_status(session: Session, user_id: str, chat_id: str, message_ids: Iterable[str], status: str) -> int:
    """Move messages forward to ``status``; returns how many changed."""
    if status not in _STATUS_ORDER:
        return 0
    earlier = _STATUS_ORDER[: _STATUS_ORDER.index(status)]
    statement = (
        update(WhatsAppMessage)
        .where(
            *_visible(user_id),
            _same_chat(chat_id),
            WhatsAppMessage.id.in_(list(message_ids)),
            WhatsAppMessage.status.in_(earlier),
        )
        .values(status=status)
    )
    return session.execute(statement).rowcount


def remove_message(session: Session, user_id: str, chat_id: str, message_id: str) -> bool:
    """Erase a message but keep its id, and refresh the chat preview if it showed this message."""
    values = {"deleted": True, "content": "", "media": None, "media_data": None, "reactions": []}
    if not update_message(session, user_id, chat_id, message_id, values):
        return False
    chat = session.scalar(select(WhatsAppChat).where(WhatsAppChat.user_id == user_id, WhatsAppChat.id == chat_id))
    if chat and (chat.last_message or {}).get("id") == message_id:
        latest = list_messages(session, user_id, chat_id, limit=1)
        update_chat(session, user_id, chat_id, {"last_message": json_safe(message_preview(latest[0])) if latest else None})
    return True
