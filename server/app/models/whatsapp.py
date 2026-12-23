"""WhatsApp bridge models — chats, messages and messages waiting for approval.

WhatsApp ids are only unique within one linked account (two people in the same
group see the same chat and message ids), so every key includes the user.
"""

from sqlalchemy import JSON, Boolean, Column, DateTime, ForeignKey, Integer, PrimaryKeyConstraint, String, Text
from sqlalchemy.orm import deferred

from app.db.session import Base
from app.models._shared import utc_now


class WhatsAppChat(Base):
    __tablename__ = "whatsapp_chats"

    id = Column(String(128), nullable=False)
    user_id = Column(String(64), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    name = Column(String(255), nullable=False)
    phone_number = Column(String(64), nullable=True)
    avatar_url = Column(Text, nullable=True)
    is_group = Column(Boolean, default=False, nullable=False)
    participants = Column(JSON, default=list, nullable=True)
    description = Column(Text, nullable=True)
    unread_count = Column(Integer, default=0, nullable=False)
    last_message = Column(JSON, nullable=True)
    is_pinned = Column(Boolean, default=False, nullable=False)
    is_muted = Column(Boolean, default=False, nullable=False)
    is_archived = Column(Boolean, default=False, nullable=False)
    eve_auto_reply = Column(Boolean, default=False, nullable=False)
    # Set when the user deletes the chat; anything older stays hidden and is not synced again.
    cleared_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    # Time of the last message, not of the last edit: the chat list is sorted and paged by it.
    updated_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    __table_args__ = (PrimaryKeyConstraint("user_id", "id"),)


class WhatsAppMessage(Base):
    __tablename__ = "whatsapp_messages"

    id = Column(String(128), nullable=False)
    user_id = Column(String(64), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    chat_id = Column(String(128), index=True, nullable=False)
    sender_id = Column(String(128), nullable=False)
    sender_name = Column(String(255), nullable=True)
    is_from_me = Column(Boolean, default=False, nullable=False)
    is_eve = Column(Boolean, default=False, nullable=False)
    content = Column(Text, default="", nullable=False)
    timestamp = Column(DateTime(timezone=True), index=True, nullable=False)
    status = Column(String(64), default="delivered", nullable=False)
    media = Column(JSON, nullable=True)
    # The file itself as a data URI, kept apart so that listing messages never reads it.
    media_data = deferred(Column(Text, nullable=True))
    reply_to_message_id = Column(String(128), nullable=True)
    reactions = Column(JSON, default=list, nullable=True)
    is_forwarded = Column(Boolean, default=False, nullable=False)
    is_starred = Column(Boolean, default=False, nullable=False)
    is_pinned = Column(Boolean, default=False, nullable=False)
    # Deleted messages keep their row so the next sync does not bring them back.
    deleted = Column(Boolean, default=False, nullable=False)
    sender_avatar_url = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    __table_args__ = (PrimaryKeyConstraint("user_id", "id"),)


class WhatsAppApproval(Base):
    """A message Eve wants to send. It is sent and removed when the user approves it."""

    __tablename__ = "whatsapp_approvals"

    id = Column(String(64), primary_key=True)
    user_id = Column(String(64), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    chat_id = Column(String(128), nullable=False)
    content = Column(Text, nullable=False)
    # Whether it goes out as Eve's own answer instead of as the user's message.
    as_eve = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
