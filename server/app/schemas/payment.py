from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, model_validator

MAX_AMOUNT = 1_000_000_000

Kind = Literal["subscription", "payment"]
Repeats = Literal["none", "weekly", "monthly", "quarterly", "yearly"]
Title = Annotated[str, Field(min_length=1, max_length=200)]
Currency = Annotated[str, Field(pattern=r"^[A-Z]{3}$")]
Amount = Annotated[float, Field(ge=0, le=MAX_AMOUNT, allow_inf_nan=False)]
DueDate = Annotated[date, Field(ge=date(2000, 1, 1), le=date(2100, 12, 31))]
ReminderDays = Annotated[int, Field(ge=0, le=30)]

_REQUIRED_FIELDS = frozenset(
    {"title", "kind", "currency", "due_date", "repeats", "billing_day", "auto_pay", "completed"}
)


class PaymentCreate(BaseModel):
    title: Title
    kind: Kind = "payment"
    amount: Amount | None = None
    currency: Currency = "USD"
    due_date: DueDate
    repeats: Repeats = "none"
    auto_pay: bool = False
    # How many days before the deadline to remind; None never does
    reminder_days: ReminderDays | None = 3


class PaymentUpdate(BaseModel):
    title: Title | None = None
    kind: Kind | None = None
    amount: Amount | None = None
    currency: Currency | None = None
    due_date: DueDate | None = None
    repeats: Repeats | None = None
    auto_pay: bool | None = None
    reminder_days: ReminderDays | None = None
    # Sent back as they were to undo a "mark as paid"
    billing_day: int | None = Field(default=None, ge=1, le=31)
    last_paid_on: date | None = None
    completed: bool | None = None

    @model_validator(mode="after")
    def require_change(self):
        if not self.model_fields_set:
            raise ValueError("At least one payment field is required.")
        empty = sorted(name for name in self.model_fields_set & _REQUIRED_FIELDS if getattr(self, name) is None)
        if empty:
            raise ValueError(f"These fields cannot be empty: {', '.join(empty)}.")
        return self


class PaymentResponse(BaseModel):
    id: str
    title: str
    kind: Kind
    amount: float | None
    currency: str
    due_date: date
    repeats: Repeats
    billing_day: int
    auto_pay: bool
    reminder_days: int | None
    last_paid_on: date | None
    completed: bool
    created_at: datetime | None = None
    updated_at: datetime | None = None
