"""Unit tests for Quick Drop ICS & PDF parsers and intake triage routing."""

from app.services.intake.extractor import parse_extracted_json
from app.services.intake.parsers import parse_ics_events


def test_parse_ics_events_extracts_vevents():
    ics = """BEGIN:VCALENDAR
VERSION:2.0
BEGIN:VEVENT
UID:evt-1@stride
DTSTART:20261215T100000Z
DTEND:20261215T113000Z
SUMMARY:Compiler Design Lecture
DESCRIPTION:Room 302
END:VEVENT
BEGIN:VEVENT
UID:evt-2@stride
DTSTART:20261216
SUMMARY:Project Submission Deadline
END:VEVENT
END:VCALENDAR"""
    events = parse_ics_events(ics)
    assert len(events) == 2
    assert events[0]["title"] == "Compiler Design Lecture"
    assert events[0]["proposed_kind"] == "timetable_block"
    assert events[0]["start_at"].startswith("2026-12-15T10:00:00")
    assert events[1]["all_day"] is True


def test_parse_extracted_json_handles_fenced_blocks():
    raw = """```json
    {"items": [{"proposed_kind": "todo", "title": "Review PR #42", "duration_minutes": 45, "priority": "high"}]}
    ```"""
    items = parse_extracted_json(raw)
    assert len(items) == 1
    assert items[0]["title"] == "Review PR #42"
    assert items[0]["duration_minutes"] == 45
