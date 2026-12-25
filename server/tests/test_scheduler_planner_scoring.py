"""Unit tests for Pillar 5 (Smarter Scheduler AI scoring, best-fit gap packing, and rationale)."""

from datetime import date, datetime, timezone
from types import SimpleNamespace

from app.schemas.scheduler import SchedulerPreferences
from app.services.scheduler.planner import _place_in_slots, _score_todo


def test_score_todo_prioritizes_overdue_and_today_tasks():
    ref = date(2026, 12, 25)
    overdue = SimpleNamespace(priority="medium", due_date=date(2026, 12, 24), created_at="2026-12-20")
    today = SimpleNamespace(priority="medium", due_date=date(2026, 12, 25), created_at="2026-12-20")
    next_week = SimpleNamespace(priority="urgent", due_date=date(2027, 1, 2), created_at="2026-12-20")

    ordered = sorted([next_week, today, overdue], key=lambda t: _score_todo(t, ref))
    assert ordered == [overdue, today, next_week]


def test_short_task_uses_best_fit_gap_to_protect_deep_work_block():
    day = date(2026, 12, 25)
    prefs = SchedulerPreferences(work_start="09:00", work_end="18:00", buffer_minutes=0, timezone="UTC")
    # Two free gaps: a 3-hour morning deep-work block (09:00-12:00) and a tight 30-min gap (13:00-13:30)
    free_by_day = {
        day: [
            (datetime(2026, 12, 25, 9, 0, tzinfo=timezone.utc), datetime(2026, 12, 25, 12, 0, tzinfo=timezone.utc)),
            (datetime(2026, 12, 25, 13, 0, tzinfo=timezone.utc), datetime(2026, 12, 25, 13, 30, tzinfo=timezone.utc)),
        ]
    }
    placed = _place_in_slots(free_by_day, [day], 25, "any", prefs, due_date=None, priority="medium", ref_day=day)
    assert placed is not None
    start, end, reason = placed
    # Quick medium task should take the 13:00 tight gap, leaving 09:00-12:00 intact
    assert start.hour == 13
    assert "best-fit" in reason.lower()


def test_urgent_due_today_slot_produces_clear_rationale():
    day = date(2026, 12, 25)
    prefs = SchedulerPreferences(work_start="09:00", work_end="18:00", buffer_minutes=0, timezone="UTC")
    free_by_day = {
        day: [
            (datetime(2026, 12, 25, 9, 0, tzinfo=timezone.utc), datetime(2026, 12, 25, 12, 0, tzinfo=timezone.utc)),
        ]
    }
    placed = _place_in_slots(free_by_day, [day], 60, "morning", prefs, due_date=day, priority="urgent", ref_day=day)
    assert placed is not None
    _, _, reason = placed
    assert "Urgent priority" in reason
    assert "due today" in reason
    assert "morning" in reason
