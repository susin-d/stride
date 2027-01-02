"""Shareable booking / availability link model."""

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text

from app.db.session import Base
from app.models._shared import generate_uuid, utc_now


class BookingLink(Base):
    __tablename__ = "booking_links"

    id = Column(String(64), primary_key=True, default=generate_uuid)
    user_id = Column(String(64), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    slug = Column(String(80), unique=True, index=True, nullable=False)
    title = Column(String(200), nullable=False)
    description = Column(Text, default="", nullable=False)
    duration_minutes = Column(Integer, default=30, nullable=False)
    buffer_minutes = Column(Integer, default=10, nullable=False)
    window_days = Column(Integer, default=14, nullable=False)
    enabled = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)
