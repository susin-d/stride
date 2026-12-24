"""Payment deadlines and the reminders before them."""

from datetime import date, datetime, timezone

import pytest

from app.repositories.notifications import NotificationRepository
from app.schemas.payment import PaymentCreate, PaymentUpdate
from app.services import payments
from app.services.payments.dates import next_due_date
from tests.support.db import get_sql_client, seed_user

UID = "user-1"


@pytest.fixture(autouse=True)
def user(db):
    seed_user(uid=UID, email="user@example.com")


@pytest.fixture(autouse=True)
def utc_user(monkeypatch):
    for module in ("records", "reminders"):
        monkeypatch.setattr(f"app.services.payments.{module}.user_zone", lambda *_: timezone.utc)


def _add(**fields):
    values = {"title": "Rent", "due_date": "2099-06-10", "reminder_days": 3} | fields
    return payments.create_payment(get_sql_client(), UID, PaymentCreate(**values))


def _send(day, hour=9):
    now = datetime.fromisoformat(f"2099-{day}T{hour:02}:00:00+00:00")
    return payments.send_due_reminders(get_sql_client(), now=now)["sent_count"]


def _notifications():
    items, _, _ = NotificationRepository(get_sql_client(), UID).list_page(None, 20)
    return [(item["title"], item["message"], item["type"]) for item in items]


@pytest.mark.parametrize(("due", "repeats", "expected"), [
    ("2026-12-28", "weekly", "2027-01-04"),
    ("2026-12-31", "monthly", "2027-01-31"),
    ("2027-01-31", "monthly", "2027-02-28"),
    ("2026-11-30", "quarterly", "2027-02-28"),
    ("2028-02-29", "yearly", "2029-02-28"),
])
def test_next_due_date(due, repeats, expected):
    day = date.fromisoformat(due)
    assert next_due_date(day, repeats, day.day).isoformat() == expected


def test_reminds_once_in_the_morning(db):
    _add(amount=1200, currency="INR")
    assert _send("06-06") == 0
    assert _send("06-07", hour=5) == 0
    assert _send("06-07") == 1
    assert _send("06-08") == 0
    assert _notifications() == [("Rent is due in 3 days", "Due on 10 June 2099 · INR 1,200.00", "payment_due")]


def test_no_reminder_when_turned_off_paid_or_deleted(db):
    _add(reminder_days=None)
    payments.mark_paid(get_sql_client(), UID, _add().id)
    payments.delete_payment(get_sql_client(), UID, _add().id)
    assert _send("06-10") == 0


def test_renaming_does_not_remind_again_but_a_new_date_does(db):
    payment = _add()
    assert _send("06-07") == 1
    payments.update_payment(get_sql_client(), UID, payment.id, PaymentUpdate(title="Flat", due_date="2099-06-10"))
    assert _send("06-08") == 0
    payments.update_payment(get_sql_client(), UID, payment.id, PaymentUpdate(due_date="2099-06-12"))
    assert _send("06-12") == 1


@pytest.mark.parametrize("reminder_days", [0, 7, 30])
def test_automatic_payments_remind_once_for_each_deadline(db, reminder_days):
    _add(repeats="weekly", auto_pay=True, reminder_days=reminder_days)
    sent = sum(_send(f"06-{day:02}") for day in range(1, 31))
    # 10, 17 and 24 June, plus the later ones whose notice falls in June
    assert sent == {0: 3, 7: 4, 30: 4}[reminder_days]
    assert len({message for _, message, _ in _notifications()}) == sent
