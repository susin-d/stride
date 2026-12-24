"""Time zones of calendar files: known names such as "Asia/Kolkata", or rules that the file itself defines."""

from __future__ import annotations

import re
from calendar import monthrange
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone, tzinfo
from zoneinfo import ZoneInfo

_WEEKDAYS = ("MO", "TU", "WE", "TH", "FR", "SA", "SU")
_LOCAL_FORMAT = "%Y%m%dT%H%M%S"


@dataclass(frozen=True)
class _Observance:
    """Standard or daylight saving time: when it starts, and its offset from UTC."""

    is_standard: bool
    first_start: datetime
    offset: timedelta
    rule: dict[str, str]

    def start_in(self, year: int) -> datetime | None:
        if year < self.first_start.year or (not self.rule and year != self.first_start.year):
            return None
        until = self.rule.get("UNTIL", "")[:4]
        if until and year > int(until):
            return None
        month = int(self.rule.get("BYMONTH", self.first_start.month))
        weekday = re.fullmatch(r"([+-]?\d)(MO|TU|WE|TH|FR|SA|SU)", self.rule.get("BYDAY", ""))
        if not weekday:
            return self.first_start.replace(year=year, month=month)
        position, wanted = int(weekday[1]), _WEEKDAYS.index(weekday[2])
        first_weekday, day_count = monthrange(year, month)
        days = range(1 + (wanted - first_weekday) % 7, day_count + 1, 7)
        day = days[position - 1 if position > 0 else position]
        return self.first_start.replace(year=year, month=month, day=day)


def _fields(component: str) -> dict[str, str]:
    lines = (line.split(":", 1) for line in component.splitlines() if ":" in line)
    return {name.split(";", 1)[0].strip().upper(): value.strip() for name, value in lines}


def _offset(text: str) -> timedelta:
    sign = -1 if text.startswith("-") else 1
    digits = text.lstrip("+-")
    return sign * timedelta(hours=int(digits[:2]), minutes=int(digits[2:4]))


def _observances(definition: str) -> list[_Observance]:
    found = []
    for kind, body in re.findall(r"BEGIN:(STANDARD|DAYLIGHT)(.*?)END:\1", definition, flags=re.DOTALL):
        fields = _fields(body)
        try:
            found.append(
                _Observance(
                    is_standard=kind == "STANDARD",
                    first_start=datetime.strptime(fields["DTSTART"], _LOCAL_FORMAT),
                    offset=_offset(fields["TZOFFSETTO"]),
                    rule=dict(part.split("=", 1) for part in fields.get("RRULE", "").upper().split(";") if "=" in part),
                )
            )
        except (KeyError, ValueError):
            continue  # an unreadable rule leaves the others usable
    return found


def _known_zone(name: str) -> ZoneInfo | None:
    """Some programs put a path in front, as in "/mozilla.org/20050126_1/Europe/Berlin"."""
    parts = name.strip("/").split("/")
    for start in range(len(parts)):
        try:
            return ZoneInfo("/".join(parts[start:]))
        except (KeyError, ValueError, OSError):
            continue
    return None


class CalendarZones:
    """Turns the local times of one calendar file into UTC."""

    def __init__(self, unfolded_ics: str, default: tzinfo):
        self._default = default
        self._defined = {
            _fields(definition).get("TZID", ""): _observances(definition)
            for definition in re.findall(r"BEGIN:VTIMEZONE(.*?)END:VTIMEZONE", unfolded_ics, flags=re.DOTALL)
        }

    def to_utc(self, local: datetime, zone_name: str | None) -> datetime:
        """Times without a zone, or with one that nobody defines, are in the user's time zone."""
        zone = _known_zone(zone_name) if zone_name else None
        observances = self._defined.get(zone_name or "")
        if zone is None and observances:
            return (local - _offset_at(observances, local)).replace(tzinfo=timezone.utc)
        return local.replace(tzinfo=zone or self._default).astimezone(timezone.utc)


def _offset_at(observances: list[_Observance], local: datetime) -> timedelta:
    starts = [
        (start, observance.offset)
        for observance in observances
        for year in (local.year - 1, local.year)
        if (start := observance.start_in(year)) and start <= local
    ]
    if starts:
        return max(starts)[1]
    # Rules without repetition began long ago; the latest one still applies
    begun = [o for o in observances if o.first_start <= local]
    if begun:
        return max(begun, key=lambda o: o.first_start).offset
    return next((o for o in observances if o.is_standard), observances[0]).offset
