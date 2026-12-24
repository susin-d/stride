"""Accounts of other services that users linked through OAuth."""

from sqlalchemy import JSON, Column, DateTime, ForeignKey, Index, String

from app.db.session import Base
from app.models._shared import generate_uuid, utc_now


class IntegrationAccount(Base):
    __tablename__ = "integration_accounts"

    id = Column(String(64), primary_key=True, default=generate_uuid)
    user_id = Column(String(64), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    provider = Column(String(64), nullable=False)  # gmail, google_calendar, google_chat, google_contacts
    account_id = Column(String(64), nullable=False)  # hash of the email or subject, see integration_account_id
    data = Column(JSON, default=dict, nullable=False)  # profile and tokens; tokens are encrypted
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    __table_args__ = (Index("ux_integration_accounts_account", "user_id", "provider", "account_id", unique=True),)
