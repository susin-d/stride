"""Unit tests for timetable conflict detection, recurring expansion, and free-slot packing."""

from datetime import date, datetime, timezone

from app.schemas.scheduler import SchedulerPreferences
from app.services.scheduler.conflicts import detect_conflicts, expand_recurring_blocks
from app.services.scheduler.planner import find_free_slots


def test_expand_recurring_weekly_blocks():
    blocks = [
        {
            "id": "routine-1",
            "title": "Algorithms Lecture",
            "start_at": "2026-11-30T10:00:00+00:00",
            "end_at": "2026-11-30T11:30:00+00:00",
            "recurrence_rule": "WEEKLY:MO,WE",
        }
    ]
    win_start = datetime(2026, 11, 30, 0, 0, tzinfo=timezone.utc)
    win_end = datetime(2026, 12, 4, 0, 0, tzinfo=timezone.utc)
    expanded = expand_recurring_blocks(blocks, win_start, win_end)
    assert len(expanded) == 2
    assert expanded[0]["start_at"].startswith("2026-11-30T10:00:00")
    assert expanded[1]["start_at"].startswith("2026-12-02T10:00:00")


def test_detect_conflicts_flags_overlapping_blocks():
    blocks = [
        {
            "id": "b1",
            "title": "Standup",
            "start_at": "2026-12-01T09:00:00+00:00",
            "end_at": "2026-12-01T10:00:00+00:00",
        },
        {
            "id": "b2",
            "title": "Deep Work",
            "start_at": "2026-12-01T09:30:00+00:00",
            "end_at": "2026-12-01T11:00:00+00:00",
        },
        {
            "id": "b3",
            "title": "Lunch",
            "start_at": "2026-12-01T12:00:00+00:00",
            "end_at": "2026-12-01T13:00:00+00:00",
        },
    ]
    conflicts = detect_conflicts(blocks)
    assert len(conflicts) == 2
    titles = {c.title for c in conflicts}
    assert titles == {"Standup", "Deep Work"}


def test_find_free_slots_respects_buffers_and_work_hours():
    prefs = SchedulerPreferences(work_start="09:00", work_end="12:00", buffer_minutes=15, schedule_weekends=True)
    busy = [
        (
            datetime(2026, 12, 10, 10, 0, tzinfo=timezone.utc),
            datetime(2026, 12, 10, 11, 0, tzinfo=timezone.utc),
        )
    ]
    slots = find_free_slots(busy, date(2026, 12, 10), prefs, min_minutes=15)
    assert len(slots) == 2
    assert slots[0] == (
        datetime(2026, 12, 10, 9, 0, tzinfo=timezone.utc),
        datetime(2026, 12, 10, 9, 45, tzinfo=timezone.utc),
    )
    assert slots[1] == (
        datetime(2026, 12, 10, 11, 15, tzinfo=timezone.utc),
        datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc),
    )
