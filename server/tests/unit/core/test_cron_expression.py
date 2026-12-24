"""When a cron expression is next due."""

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import pytest

from app.core.cron import CronExpression

THURSDAY = datetime(2026, 1, 1, 10, 30, tzinfo=timezone.utc)


@pytest.mark.parametrize(
    ("expression", "expected"),
    [
        ("* * * * *", "2026-01-01T10:31"),
        ("*/15 * * * *", "2026-01-01T10:45"),
        ("30 10 * * *", "2026-01-02T10:30"),  # strictly later
        ("0 */6 * * *", "2026-01-01T12:00"),
        ("0 9 * * 1", "2026-01-05T09:00"),
        ("0 9 * * MON-FRI", "2026-01-02T09:00"),
        ("0 9 * * 0", "2026-01-04T09:00"),
        ("0 9 * * 7", "2026-01-04T09:00"),
        ("0 0 1 feb *", "2026-02-01T00:00"),
        ("0 0 15 * 6", "2026-01-03T00:00"),  # the 15th or any Saturday
        ("5,50 10-11 * * *", "2026-01-01T10:50"),
        ("0 0 29 2 *", "2028-02-29T00:00"),
    ],
)
def test_next_time(expression, expected):
    assert CronExpression(expression).next_after(THURSDAY).isoformat()[:16] == expected


def test_times_are_on_the_users_clock():
    due = CronExpression("0 9 * * *").next_after(THURSDAY, ZoneInfo("Asia/Kolkata"))
    assert due == datetime(2026, 1, 2, 3, 30, tzinfo=timezone.utc)


def test_the_hour_stays_when_the_clocks_change():
    before_change = datetime(2026, 3, 28, 12, tzinfo=timezone.utc)  # Berlin moves forward on 29 March
    due = CronExpression("0 9 * * *").next_after(before_change, ZoneInfo("Europe/Berlin"))
    assert due == datetime(2026, 3, 29, 7, tzinfo=timezone.utc)


@pytest.mark.parametrize(
    "expression",
    ["", "* * * *", "*/0 * * * *", "60 * * * *", "* 24 * * *", "* * 0 * *", "* * * 13 *", "* * * * 8", "5-1 * * * *",
     "x * * * *", "-1 * * * *", "1,, * * * *", "* * 31 2 *", "*/-5 * * * *"],
)
def test_unusable_expressions_are_refused(expression):
    with pytest.raises(ValueError):
        CronExpression(expression)
