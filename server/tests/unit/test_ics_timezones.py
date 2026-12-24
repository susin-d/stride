"""Unit tests: events of calendar files start at the hour their time zone says."""

from zoneinfo import ZoneInfo

import pytest

from app.services.intake.parsers import parse_ics_events

KOLKATA = ZoneInfo("Asia/Kolkata")

# Outlook names zones its own way and explains them in the file
OUTLOOK_ZONES = """BEGIN:VTIMEZONE
TZID:Custom Eastern
BEGIN:STANDARD
DTSTART:16010101T020000
TZOFFSETFROM:-0400
TZOFFSETTO:-0500
RRULE:FREQ=YEARLY;INTERVAL=1;BYDAY=1SU;BYMONTH=11
END:STANDARD
BEGIN:DAYLIGHT
DTSTART:16010101T020000
TZOFFSETFROM:-0500
TZOFFSETTO:-0400
RRULE:FREQ=YEARLY;INTERVAL=1;BYDAY=2SU;BYMONTH=3
END:DAYLIGHT
END:VTIMEZONE
BEGIN:VTIMEZONE
TZID:(UTC+05:30) Chennai, Kolkata, Mumbai, New Delhi
BEGIN:STANDARD
DTSTART:16010101T000000
TZOFFSETFROM:+0530
TZOFFSETTO:+0530
END:STANDARD
END:VTIMEZONE
"""


def _event(start: str, end: str = "", zones: str = ""):
    end_line = f"DTEND{end}\n" if end else ""
    ics = f"BEGIN:VCALENDAR\n{zones}BEGIN:VEVENT\nUID:1\nSUMMARY:Class\nDTSTART{start}\n{end_line}END:VEVENT\nEND:VCALENDAR"
    return parse_ics_events(ics, zone=KOLKATA)[0]


@pytest.mark.parametrize("start, expected", [
    (":20260115T100000Z", "2026-01-15T10:00"),
    (";TZID=America/New_York:20260115T100000", "2026-01-15T15:00"),
    (";TZID=America/New_York:20260715T100000", "2026-07-15T14:00"),
    (';TZID="Europe/Berlin":20260115T100000', "2026-01-15T09:00"),
    (";TZID=/mozilla.org/20050126_1/Europe/Berlin:20260115T100000", "2026-01-15T09:00"),
    (":20260115T100000", "2026-01-15T04:30"),  # names no zone: the user's
    (";TZID=Nobody Knows:20260115T100000", "2026-01-15T04:30"),
])
def test_start_is_converted_from_its_zone(start, expected):
    assert _event(start)["start_at"][:16] == expected


@pytest.mark.parametrize("day, expected", [
    ("20260307", "15:00"), ("20260309", "14:00"),  # daylight saving begins on 8 March
    ("20261031", "14:00"), ("20261102", "15:00"),  # and ends on 1 November
])
def test_zone_defined_in_the_file_follows_its_rules(day, expected):
    event = _event(f";TZID=Custom Eastern:{day}T100000", zones=OUTLOOK_ZONES)
    assert event["start_at"][11:16] == expected


def test_quoted_zone_name_may_contain_a_colon():
    event = _event(';TZID="(UTC+05:30) Chennai, Kolkata, Mumbai, New Delhi":20260115T100000', zones=OUTLOOK_ZONES)
    assert event["start_at"][:16] == "2026-01-15T04:30"


def test_whole_day_is_the_day_of_the_user():
    event = _event(";VALUE=DATE:20260115")
    assert (event["all_day"], event["start_at"][:16], event["end_at"][:16]) == (True, "2026-01-14T18:30", "2026-01-15T18:30")
