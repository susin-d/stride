"""What Eve made for the user, such as documents and presentations."""

from sqlalchemy import JSON, Boolean, Column, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import deferred, relationship

from app.db.session import Base
from app.models._shared import generate_uuid, utc_now


class EveArtifact(Base):
    __tablename__ = "eve_artifacts"

    id = Column(String(64), primary_key=True, default=generate_uuid)
    user_id = Column(String(64), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    kind = Column(String(20), nullable=False)  # document, presentation, code
    title = Column(String(200), nullable=False)
    # Goes up with every change
    version = Column(Integer, default=1, nullable=False)
    # Large, so only loaded when read. The files to download are made from the content.
    content = deferred(Column(JSON, default=dict, nullable=False))
    previous_versions = deferred(Column(JSON, default=list, nullable=False))
    deleted = Column(Boolean, default=False, nullable=False)
    deleted_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    user = relationship("User", back_populates="eve_artifacts")
