"""Focus / Pomodoro session model for actual-vs-planned time tracking."""

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text

from app.db.session import Base
from app.models._shared import generate_uuid, utc_now


class FocusSession(Base):
    __tablename__ = "focus_sessions"

    id = Column(String(64), primary_key=True, default=generate_uuid)
    user_id = Column(String(64), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    todo_id = Column(String(64), nullable=True, index=True)
    block_id = Column(String(64), nullable=True)
    title = Column(String(255), default="Focus session", nullable=False)
    planned_minutes = Column(Integer, default=25, nullable=False)
    actual_minutes = Column(Integer, default=0, nullable=False)
    started_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    ended_at = Column(DateTime(timezone=True), nullable=True)
    completed = Column(Boolean, default=False, nullable=False)
    notes = Column(Text, default="", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)
