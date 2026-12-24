"""When a cron expression such as ``0 9 * * 1`` is next due."""

from collections.abc import Iterator
from datetime import datetime, time, timedelta, timezone, tzinfo

_MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
_WEEKDAYS = ("sun", "mon", "tue", "wed", "thu", "fri", "sat")

# Name, first and last value, and names for the values
_FIELDS = (
    ("minute", 0, 59, ()),
    ("hour", 0, 23, ()),
    ("day of the month", 1, 31, ()),
    ("month", 1, 12, _MONTHS),
    ("day of the week", 0, 7, _WEEKDAYS),
)
_SUNDAY_ALIAS = 7
# 29 February can be eight years away (around 2100)
_MAX_DAYS_AHEAD = 366 * 8


def _number(text: str, first: int, names: tuple[str, ...]) -> int:
    if text.lower() in names:
        return names.index(text.lower()) + first
    if not (text.isascii() and text.isdigit()):
        raise ValueError
    return int(text)


def _values(text: str, first: int, last: int, names: tuple[str, ...]) -> set[int]:
    values: set[int] = set()
    for part in text.split(","):
        span, slash, step_text = part.partition("/")
        step = _number(step_text, 0, ()) if slash else 1
        if span == "*":
            start, end = first, last
        else:
            start_text, dash, end_text = span.partition("-")
            start = _number(start_text, first, names)
            end = _number(end_text, first, names) if dash else (last if slash else start)
        if step < 1 or not first <= start <= end <= last:
            raise ValueError
        values.update(range(start, end + 1, step))
    return values


class CronExpression:
    """Minute, hour, day of the month, month and day of the week. Raises ValueError when unusable."""

    def __init__(self, expression: str):
        parts = expression.split()
        if len(parts) != len(_FIELDS):
            raise ValueError("A cron expression has five fields, for example '0 9 * * 1' for Mondays at 9:00.")
        fields = []
        for text, (name, first, last, names) in zip(parts, _FIELDS, strict=True):
            try:
                fields.append(_values(text, first, last, names))
            except ValueError:
                raise ValueError(f"'{text}' is not a valid {name} in a cron expression.") from None
        self._minutes, self._hours = sorted(fields[0]), sorted(fields[1])
        self._month_days, self._months = fields[2], fields[3]
        self._weekdays = {0 if day == _SUNDAY_ALIAS else day for day in fields[4]}
        # As in every cron: with both kinds of days given, either of them is enough
        self._either_day = not parts[2].startswith("*") and not parts[4].startswith("*")
        self.next_after(datetime.now(timezone.utc))  # refuses dates that do not exist, such as 31 February

    def _runs_on(self, day: datetime) -> bool:
        if day.month not in self._months:
            return False
        in_month, in_week = day.day in self._month_days, day.isoweekday() % 7 in self._weekdays
        return in_month or in_week if self._either_day else in_month and in_week

    def _local_times(self, start: datetime) -> Iterator[datetime]:
        for offset in range(_MAX_DAYS_AHEAD):
            day = start + timedelta(days=offset)
            if self._runs_on(day):
                for hour in self._hours:
                    for minute in self._minutes:
                        yield datetime.combine(day.date(), time(hour, minute))

    def next_after(self, moment: datetime, zone: tzinfo = timezone.utc) -> datetime:
        """The first time after ``moment`` on the clocks of ``zone``, in UTC."""
        for local in self._local_times(moment.astimezone(zone)):
            due = local.replace(tzinfo=zone).astimezone(timezone.utc)
            if due > moment:
                return due
        raise ValueError("This cron expression never comes due.")
