"""Links between two workspace records of any kind, such as a task and a project."""

from sqlalchemy import Column, DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import relationship

from app.db.session import Base
from app.models._shared import generate_uuid, utc_now


class RecordLink(Base):
    """Has no direction: the side whose (kind, id) sorts first is always ``a``, so a pair exists once."""

    __tablename__ = "record_links"

    id = Column(String(64), primary_key=True, default=generate_uuid)
    user_id = Column(String(64), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    a_kind = Column(String(32), nullable=False)
    a_id = Column(String(64), nullable=False)
    b_kind = Column(String(32), nullable=False)
    b_id = Column(String(64), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    user = relationship("User", back_populates="record_links")

    __table_args__ = (UniqueConstraint("user_id", "a_kind", "a_id", "b_kind", "b_id", name="uq_record_links_pair"),)
