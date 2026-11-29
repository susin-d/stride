"""Scheduler domain models — timetable blocks (and upcoming intake/sources)."""

from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, JSON, String, Text

from app.db.session import Base
from app.models._shared import generate_uuid, utc_now


class TimetableBlock(Base):
    __tablename__ = "timetable_blocks"

    id = Column(String(64), primary_key=True, default=generate_uuid)
    user_id = Column(String(64), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    block_type = Column(String(32), default="event", nullable=False)
    start_at = Column(DateTime(timezone=True), nullable=False)
    end_at = Column(DateTime(timezone=True), nullable=False)
    all_day = Column(Boolean, default=False, nullable=False)
    recurrence_rule = Column(String(255), nullable=True)
    todo_id = Column(String(64), nullable=True)
    source = Column(String(64), default="manual", nullable=False)
    source_ref_id = Column(String(255), nullable=True)
    external_calendar_id = Column(String(255), nullable=True)
    external_event_id = Column(String(255), nullable=True)
    locked = Column(Boolean, default=False, nullable=False)
    status = Column(String(32), default="scheduled", nullable=False)
    block_metadata = Column("metadata", JSON, default=dict, nullable=False)
    deleted = Column(Boolean, default=False, nullable=False)
    deleted_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)



class SchedulerIntakeItem(Base):
    __tablename__ = "scheduler_intake_items"

    id = Column(String(64), primary_key=True, default=generate_uuid)
    user_id = Column(String(64), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    source = Column(String(64), nullable=False)
    source_ref_id = Column(String(255), nullable=True)
    source_label = Column(String(255), default="", nullable=False)
    raw_excerpt = Column(Text, default="", nullable=False)
    proposed_kind = Column(String(32), default="todo", nullable=False)
    title = Column(String(300), nullable=False)
    notes = Column(Text, default="", nullable=False)
    due_date = Column(String(64), nullable=True)
    start_at = Column(DateTime(timezone=True), nullable=True)
    end_at = Column(DateTime(timezone=True), nullable=True)
    duration_minutes = Column(Integer, default=30, nullable=False)
    priority = Column(String(32), default="medium", nullable=False)
    confidence = Column(Float, default=0.8, nullable=False)
    conflict_summary = Column(JSON, default=list, nullable=False)
    status = Column(String(32), default="pending", nullable=False)
    target_record_id = Column(String(64), nullable=True)
    payload = Column(JSON, default=dict, nullable=False)
    deleted = Column(Boolean, default=False, nullable=False)
    deleted_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)


class SchedulerSource(Base):
    __tablename__ = "scheduler_sources"

    id = Column(String(64), primary_key=True, default=generate_uuid)
    user_id = Column(String(64), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    provider = Column(String(64), nullable=False)
    label = Column(String(255), nullable=False)
    enabled = Column(Boolean, default=True, nullable=False)
    auto_apply = Column(Boolean, default=False, nullable=False)
    sync_interval_minutes = Column(Integer, default=30, nullable=False)
    encrypted_config = Column(Text, default="", nullable=False)
    webhook_token_hash = Column(String(128), nullable=True)
    last_synced_at = Column(DateTime(timezone=True), nullable=True)
    last_error = Column(Text, nullable=True)
    deleted = Column(Boolean, default=False, nullable=False)
    deleted_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

