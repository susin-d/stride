"""When a cron expression such as "0 9 * * 1-5" comes next in a time zone."""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone, tzinfo

_MONTHS = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")
_WEEKDAYS = ("SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT")
_FIELD_COUNT = 5
_PART = re.compile(r"(\*|\w+)(?:-(\w+))?(?:/(\d+))?")
# 29 February can be 8 years away, around a century without a leap day
_SEARCHED_DAYS = 8 * 366


def _number(text: str, names: tuple[str, ...], first_name: int) -> int:
    return names.index(text) + first_name if text in names else int(text)


def _read_field(field: str, low: int, high: int, names: tuple[str, ...] = (), first_name: int = 0) -> frozenset[int]:
    values: set[int] = set()
    for part in field.upper().split(","):
        match = _PART.fullmatch(part)
        if not match:
            raise ValueError(part)
        start_text, end_text, step_text = match.groups()
        if start_text == "*":
            if end_text:
                raise ValueError(part)
            start, end = low, high
        else:
            start = _number(start_text, names, first_name)
            end = _number(end_text, names, first_name) if end_text else (high if step_text else start)
        if names is _WEEKDAYS and end == 0 < start:
            end = 7  # "FRI-SUN"
        step = int(step_text or 1)
        if not (low <= start <= end <= high and step):
            raise ValueError(part)
        values.update(range(start, end + 1, step))
    return frozenset(values)


@dataclass(frozen=True)
class CronExpression:
    """Minute, hour, day of the month, month and weekday, with lists, ranges, steps and English names."""

    minutes: frozenset[int]
    hours: frozenset[int]
    days: frozenset[int]
    months: frozenset[int]
    weekdays: frozenset[int]
    every_hour: bool
    any_day: bool
    any_weekday: bool

    @classmethod
    def parse(cls, text: str) -> CronExpression:
        fields = text.split()
        try:
            minute, hour, day, month, weekday = fields
            return cls(
                minutes=_read_field(minute, 0, 59),
                hours=_read_field(hour, 0, 23),
                days=_read_field(day, 1, 31),
                months=_read_field(month, 1, 12, _MONTHS, 1),
                # Sunday is both 0 and 7
                weekdays=frozenset(value % 7 for value in _read_field(weekday, 0, 7, _WEEKDAYS)),
                every_hour=hour.startswith("*"),
                any_day=day.startswith("*"),
                any_weekday=weekday.startswith("*"),
            )
        except ValueError as error:
            raise ValueError(
                f"'{text}' is not a cron expression. Use {_FIELD_COUNT} fields: minute, hour, day of the month, month "
                "and weekday, such as '0 9 * * 1-5' for weekdays at 9:00."
            ) from error

    def next_after(self, moment: datetime, zone: tzinfo) -> datetime:
        """The first run later than ``moment``, in UTC; the fields are read in ``zone``."""
        today = moment.astimezone(zone).date()
        for offset in range(_SEARCHED_DAYS + 1):
            day = today + timedelta(days=offset)
            if self._runs_on(day):
                later = [run for run in self._runs(day, zone) if run > moment]
                if later:
                    return min(later)
        raise ValueError("This cron expression names a date that does not exist.")

    def _runs_on(self, day: date) -> bool:
        if day.month not in self.months:
            return False
        in_days, in_weekdays = day.day in self.days, day.isoweekday() % 7 in self.weekdays
        # As in every cron: when both are given, either is enough
        if self.any_day or self.any_weekday:
            return in_days and in_weekdays
        return in_days or in_weekdays

    def _runs(self, day: date, zone: tzinfo) -> Iterator[datetime]:
        """A time that the change to summer time skips runs an hour later.

        The hour that comes twice in autumn counts once, unless the schedule runs all day long.
        """
        for hour in self.hours:
            for minute in self.minutes:
                for fold in (0, 1) if self.every_hour else (0,):
                    yield datetime.combine(day, time(hour, minute, fold=fold), tzinfo=zone).astimezone(timezone.utc)
