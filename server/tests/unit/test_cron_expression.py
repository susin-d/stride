"""Unit tests: the next run that a cron expression names."""

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import pytest

from app.core.cron_expression import CronExpression

NEW_YORK = ZoneInfo("America/New_York")


def _runs(expression: str, after: str, zone=timezone.utc, count: int = 1) -> list[str]:
    moment, found = datetime.fromisoformat(after).replace(tzinfo=timezone.utc), []
    for _ in range(count):
        moment = CronExpression.parse(expression).next_after(moment, zone)
        found.append(f"{moment:%Y-%m-%d %H:%M}")
    return found


@pytest.mark.parametrize("expression, expected", [
    ("0 9 * * *", "2026-12-26 09:00"),  # 25 December 2026 is a Friday
    ("30 17 * * *", "2026-12-25 17:30"),
    ("0 9 * * 1-5", "2026-12-28 09:00"),
    ("0 9 * * MON,wed", "2026-12-28 09:00"),
    ("0 9 * * 7", "2026-12-27 09:00"),
    ("0 9 * * SAT-SUN", "2026-12-26 09:00"),
    ("*/15 * * * *", "2026-12-25 12:15"),
    ("0 */5 * * *", "2026-12-25 15:00"),
    ("0 9 1 * *", "2027-01-01 09:00"),
    ("0 9 31 * *", "2026-12-31 09:00"),
    ("0 9 1 jul *", "2027-07-01 09:00"),
    ("0 9 29 2 *", "2028-02-29 09:00"),
    ("0 9 1 * 1", "2026-12-28 09:00"),  # the 1st or a Monday
])
def test_next_run(expression, expected):
    assert _runs(expression, "2026-12-25T12:00") == [expected]


def test_runs_strictly_later():
    assert _runs("0 9 * * *", "2026-12-25T09:00") == ["2026-12-26 09:00"]


def test_day_and_hour_are_those_of_the_zone():
    # Friday 20:00 UTC is already Saturday in India
    assert _runs("0 9 * * 1-5", "2026-12-25T20:00", ZoneInfo("Asia/Kolkata")) == ["2026-12-28 03:30"]


class TestDaylightSaving:
    """In New York it starts on 8 March and ends on 1 November 2026."""

    def test_hour_stays_the_same_on_the_clock(self):
        assert _runs("0 9 * * *", "2026-03-07T00:00", NEW_YORK, 2) == ["2026-03-07 14:00", "2026-03-08 13:00"]
        assert _runs("0 9 * * *", "2026-10-31T00:00", NEW_YORK, 2) == ["2026-10-31 13:00", "2026-11-01 14:00"]

    def test_skipped_time_still_runs(self):
        assert _runs("30 2 * * *", "2026-03-08T00:00", NEW_YORK, 2) == ["2026-03-08 07:30", "2026-03-09 06:30"]

    def test_repeated_hour_counts_once_for_a_daily_run(self):
        assert _runs("30 1 * * *", "2026-11-01T00:00", NEW_YORK, 2) == ["2026-11-01 05:30", "2026-11-02 06:30"]

    def test_interval_goes_on_through_the_repeated_hour(self):
        assert _runs("*/30 * * * *", "2026-11-01T05:00", NEW_YORK, 4) == [
            "2026-11-01 05:30", "2026-11-01 06:00", "2026-11-01 06:30", "2026-11-01 07:00",
        ]


@pytest.mark.parametrize("expression", [
    "", "every day", "0 9 * *", "0 9 * * * *", "60 9 * * *", "0 24 * * *", "0 9 0 * *", "0 9 * 13 *",
    "0 9 * * 8", "*/0 * * * *", "9-5 * * * *", "0 9 * * FOO", "@daily",
])
def test_unreadable_expression_is_an_error(expression):
    with pytest.raises(ValueError, match="cron expression"):
        CronExpression.parse(expression)


def test_date_that_never_comes_is_an_error():
    with pytest.raises(ValueError, match="does not exist"):
        _runs("0 9 31 2 *", "2026-01-01T00:00")
