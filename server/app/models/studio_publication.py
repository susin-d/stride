"""Published Studio websites mapped to globally unique subdomains."""

from sqlalchemy import Column, DateTime, ForeignKey, Index, String, UniqueConstraint

from app.db.session import Base
from app.models._shared import generate_uuid, utc_now


class StudioPublication(Base):
    """Maps a unique subdomain slug to one user's Studio workspace."""

    __tablename__ = "studio_publications"

    id = Column(String(64), primary_key=True, default=generate_uuid)
    user_id = Column(String(64), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    workspace_id = Column(String(128), nullable=False)
    slug = Column(String(64), nullable=False, unique=True, index=True)
    title = Column(String(200), nullable=False, default="")
    published_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    __table_args__ = (
        UniqueConstraint("user_id", "workspace_id", name="uq_studio_publications_workspace"),
        Index("idx_studio_publications_user_workspace", "user_id", "workspace_id"),
    )
