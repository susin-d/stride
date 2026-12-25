"""Skills the user wrote for Eve. Those that come with Eve are in ``services/prompts/skills.py``."""

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import relationship

from app.db.session import Base
from app.models._shared import generate_uuid, utc_now


class EveSkill(Base):
    __tablename__ = "eve_skills"

    id = Column(String(64), primary_key=True, default=generate_uuid)
    user_id = Column(String(64), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    name = Column(String(80), nullable=False)
    # What the user types after the slash
    command = Column(String(40), nullable=False)
    description = Column(String(300), default="", nullable=False)
    instructions = Column(Text, nullable=False)
    enabled = Column(Boolean, default=True, nullable=False)
    deleted = Column(Boolean, default=False, nullable=False)
    deleted_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    user = relationship("User", back_populates="eve_skills")
