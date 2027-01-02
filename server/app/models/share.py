"""Multi-user workspace sharing model (projects, documents, timetables)."""

from sqlalchemy import Column, DateTime, ForeignKey, String

from app.db.session import Base
from app.models._shared import generate_uuid, utc_now


class WorkspaceShare(Base):
    __tablename__ = "workspace_shares"

    id = Column(String(64), primary_key=True, default=generate_uuid)
    owner_id = Column(String(64), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    resource_kind = Column(String(32), nullable=False)
    resource_id = Column(String(64), index=True, nullable=False)
    shared_with_user_id = Column(String(64), index=True, nullable=True)
    shared_with_email = Column(String(255), index=True, nullable=True)
    permission = Column(String(16), default="view", nullable=False)
    public_token = Column(String(64), unique=True, index=True, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)
