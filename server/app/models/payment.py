"""Subscriptions and payments with a deadline."""

from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import relationship

from app.db.session import Base
from app.models._shared import generate_uuid, utc_now


class Payment(Base):
    __tablename__ = "payments"

    id = Column(String(64), primary_key=True, default=generate_uuid)
    user_id = Column(String(64), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    title = Column(String(255), nullable=False)
    kind = Column(String(16), default="payment", nullable=False)
    amount = Column(Float, nullable=True)
    currency = Column(String(3), default="USD", nullable=False)
    due_date = Column(String(10), nullable=False)
    repeats = Column(String(16), default="none", nullable=False)
    # Day of the month it is due, so that the 31st returns after a shorter month
    billing_day = Column(Integer, default=1, nullable=False)
    auto_pay = Column(Boolean, default=False, nullable=False)
    reminder_days = Column(Integer, nullable=True)
    # Day of the next reminder; empty when there is none left to send
    remind_on = Column(String(10), nullable=True)
    last_paid_on = Column(String(10), nullable=True)
    # Only one-time payments end; the others move on to their next date
    completed = Column(Boolean, default=False, nullable=False)
    deleted = Column(Boolean, default=False, nullable=False)
    deleted_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    user = relationship("User", back_populates="payments")
