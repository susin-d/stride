"""Phone calls Eve wants to place, waiting for the user's approval."""

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, String, Text

from app.db.session import Base
from app.models._shared import utc_now


class CallApproval(Base):
    """The call is placed, and this row removed, when the user approves it."""

    __tablename__ = "call_approvals"

    id = Column(String(64), primary_key=True)
    user_id = Column(String(64), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    phone_number = Column(String(32), nullable=False)
    # The first words spoken when the call is answered.
    message = Column(Text, nullable=False)
    # Whether Eve calls the user, instead of calling someone for them.
    from_eve = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
