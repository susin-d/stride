"""AI Timetable Auto-Planner & Day Rebalancer."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from typing import Any

from app.db import SqlClient
from app.repositories import timetable as timetable_repo
from app.repositories import todos as todos_repo
from app.schemas.scheduler import (
    AutoPlanRequest,
    AutoPlanResponse,
    PlannedSlot,
    SchedulerPreferences,
    TimetableBlockCreate,
)
from app.schemas.todo import TodoUpdate
from app.services.scheduler.conflicts import (
    detect_conflicts,
    expand_recurring_blocks,
    merge_intervals,
    parse_dt,
)

PRIORITY_WEIGHTS = {"urgent": 4, "high": 3, "medium": 2, "low": 1}


def _parse_hhmm(raw: str, fallback: time) -> time:
    try:
        hh, mm = raw.split(":", 1)
        return time(int(hh), int(mm))
    except Exception:
        return fallback


def _window_bounds(day: date, prefs: SchedulerPreferences, window: str) -> tuple[datetime, datetime]:
    work_s = _parse_hhmm(prefs.work_start, time(9, 0))
    work_e = _parse_hhmm(prefs.work_end, time(18, 0))
    day_start = datetime.combine(day, work_s, tzinfo=timezone.utc)
    day_end = datetime.combine(day, work_e, tzinfo=timezone.utc)
    if day_end <= day_start:
        day_end = day_start + timedelta(hours=8)

    if window == "morning":
        return day_start, min(day_end, datetime.combine(day, time(12, 30), tzinfo=timezone.utc))
    if window == "afternoon":
        return (
            max(day_start, datetime.combine(day, time(12, 0), tzinfo=timezone.utc)),
            min(day_end, datetime.combine(day, time(17, 0), tzinfo=timezone.utc)),
        )
    if window == "evening":
        return max(day_start, datetime.combine(day, time(17, 0), tzinfo=timezone.utc)), day_end
    return day_start, day_end


def find_free_slots(
    busy_intervals: list[tuple[datetime, datetime]],
    day: date,
    prefs: SchedulerPreferences,
    min_minutes: int = 15,
) -> list[tuple[datetime, datetime]]:
    """Return sorted free intervals on `day` inside working hours respecting buffers."""
    if not prefs.schedule_weekends and day.weekday() >= 5:
        return []
    day_start, day_end = _window_bounds(day, prefs, "any")
    now_utc = datetime.now(timezone.utc)
    if day == now_utc.date() and now_utc > day_start:
        # Round up to next 15-minute mark
        minute_mod = (now_utc.minute + 14) // 15 * 15
        rounded = now_utc.replace(minute=0, second=0, microsecond=0) + timedelta(minutes=minute_mod)
        day_start = max(day_start, rounded)
    if day_end <= day_start:
        return []

    buffer_td = timedelta(minutes=prefs.buffer_minutes)
    buffered_busy = merge_intervals(
        [
            (max(day_start, s - buffer_td), min(day_end, e + buffer_td))
            for s, e in busy_intervals
            if e > day_start and s < day_end
        ]
    )

    free: list[tuple[datetime, datetime]] = []
    cursor = day_start
    for b_start, b_end in buffered_busy:
        if b_start > cursor and (b_start - cursor).total_seconds() >= min_minutes * 60:
            free.append((cursor, b_start))
        cursor = max(cursor, b_end)
    if day_end > cursor and (day_end - cursor).total_seconds() >= min_minutes * 60:
        free.append((cursor, day_end))
    return free


def _score_todo(todo: Any, ref_day: date) -> tuple[int, int, str]:
    prio = PRIORITY_WEIGHTS.get(str(getattr(todo, "priority", "medium")).lower(), 2)
    due = getattr(todo, "due_date", None)
    if due:
        days_left = (due - ref_day).days
        urgency = max(0, 100 - days_left * 10)
    else:
        urgency = 10
    return (-urgency, -prio, str(getattr(todo, "created_at", "") or ""))


def _place_in_slots(
    free_by_day: dict[date, list[tuple[datetime, datetime]]],
    days_order: list[date],
    duration_min: int,
    preferred_window: str,
    prefs: SchedulerPreferences,
    due_date: date | None,
) -> tuple[datetime, datetime, str] | None:
    needed = timedelta(minutes=duration_min)
    # Prefer days up to due_date first, then overflow days
    ordered_days = list(days_order)
    if due_date:
        on_time = [d for d in days_order if d <= due_date]
        late = [d for d in days_order if d > due_date]
        ordered_days = on_time + late

    for pass_idx in (0, 1):
        for day in ordered_days:
            slots = free_by_day.get(day, [])
            w_start, w_end = _window_bounds(day, prefs, preferred_window if pass_idx == 0 else "any")
            for idx, (s, e) in enumerate(slots):
                cand_start = max(s, w_start) if pass_idx == 0 else s
                cand_end = cand_start + needed
                limit_end = min(e, w_end) if pass_idx == 0 else e
                if cand_end <= limit_end:
                    # Carve slot out of free_by_day
                    new_slots = list(slots)
                    new_slots.pop(idx)
                    if cand_start > s:
                        new_slots.insert(idx, (s, cand_start))
                        idx += 1
                    buffer_end = cand_end + timedelta(minutes=prefs.buffer_minutes)
                    if buffer_end < e:
                        new_slots.insert(idx, (buffer_end, e))
                    free_by_day[day] = new_slots
                    reason = (
                        f"Matched {preferred_window} window"
                        if pass_idx == 0 and preferred_window != "any"
                        else "Placed in next open focus slot"
                    )
                    return cand_start, cand_end, reason
    return None


def plan_schedule(
    database: SqlClient,
    user_id: str,
    request: AutoPlanRequest,
) -> AutoPlanResponse:
    """Pack unscheduled todos into free timetable slots without overwriting locked blocks."""
    prefs = timetable_repo.get_preferences(database, user_id)
    start_day = date.fromisoformat(request.start_date) if request.start_date else datetime.now(timezone.utc).date()
    days_order = [start_day + timedelta(days=i) for i in range(request.days)]
    window_start = datetime.combine(start_day, time(0, 0), tzinfo=timezone.utc)
    window_end = window_start + timedelta(days=request.days)

    raw_blocks = timetable_repo.list_blocks(database, user_id, window_start, window_end)
    expanded_blocks = expand_recurring_blocks(raw_blocks, window_start, window_end)

    busy_intervals: list[tuple[datetime, datetime]] = []
    for blk in expanded_blocks:
        if blk.get("all_day") or blk.get("status") == "skipped":
            continue
        s, e = parse_dt(blk.get("start_at")), parse_dt(blk.get("end_at"))
        if s and e and e > s:
            busy_intervals.append((s, e))

    free_by_day = {
        day: find_free_slots(busy_intervals, day, prefs, min_minutes=15)
        for day in days_order
    }

    all_todos = todos_repo.list_todos(database, user_id)
    target_ids = set(request.todo_ids) if request.todo_ids else None
    candidates = [
        t
        for t in all_todos
        if not t.completed
        and not getattr(t, "locked", False)
        and (target_ids is None or t.id in target_ids)
        and (getattr(t, "scheduled_start", None) is None or target_ids is not None)
    ]
    candidates.sort(key=lambda t: _score_todo(t, start_day))

    planned: list[PlannedSlot] = []
    unscheduled: list[str] = []

    for todo in candidates:
        duration = getattr(todo, "duration_minutes", None) or prefs.default_duration_minutes
        pref_win = getattr(todo, "preferred_window", None) or prefs.focus_window or "any"
        placed = _place_in_slots(
            free_by_day,
            days_order,
            int(duration),
            str(pref_win),
            prefs,
            getattr(todo, "due_date", None),
        )
        if not placed:
            unscheduled.append(todo.id)
            continue

        slot_start, slot_end, reason = placed
        block_id: str | None = None
        if not request.dry_run:
            created_block = timetable_repo.create_block(
                database,
                user_id,
                TimetableBlockCreate(
                    title=todo.title,
                    block_type="task",
                    start_at=slot_start,
                    end_at=slot_end,
                    todo_id=todo.id,
                    source="ai_planner",
                    metadata={"priority": getattr(todo, "priority", "medium"), "reason": reason},
                ),
            )
            block_id = created_block["id"]
            todos_repo.update_todo(
                database,
                user_id,
                todo.id,
                TodoUpdate(
                    scheduled_start=slot_start,
                    scheduled_end=slot_end,
                    auto_scheduled=True,
                ),
            )

        planned.append(
            PlannedSlot(
                todo_id=todo.id,
                title=todo.title,
                priority=str(getattr(todo, "priority", "medium")),
                duration_minutes=int(duration),
                start_at=slot_start,
                end_at=slot_end,
                block_id=block_id,
                reason=reason,
            )
        )

    all_after = timetable_repo.list_blocks(database, user_id, window_start, window_end)
    conflicts = detect_conflicts(expand_recurring_blocks(all_after, window_start, window_end))
    mode_label = "Previewed" if request.dry_run else "Scheduled"
    summary = f"{mode_label} {len(planned)} task(s); {len(unscheduled)} could not fit in window."
    return AutoPlanResponse(
        dry_run=request.dry_run,
        planned=planned,
        unscheduled_todo_ids=unscheduled,
        conflicts=conflicts,
        summary=summary,
    )


def rebalance_schedule(database: SqlClient, user_id: str, days: int = 7) -> AutoPlanResponse:
    """Move stale/overdue unlocked AI-scheduled tasks into fresh future slots."""
    now_utc = datetime.now(timezone.utc)
    all_todos = todos_repo.list_todos(database, user_id)
    stale_ids: list[str] = []
    for todo in all_todos:
        if todo.completed or getattr(todo, "locked", False):
            continue
        sched_end = getattr(todo, "scheduled_end", None)
        if sched_end is None:
            stale_ids.append(todo.id)
        else:
            dt_end = parse_dt(sched_end)
            if dt_end and dt_end < now_utc:
                stale_ids.append(todo.id)

    if stale_ids:
        blocks = timetable_repo.list_blocks(database, user_id)
        stale_set = set(stale_ids)
        for blk in blocks:
            if blk.get("todo_id") in stale_set and not blk.get("locked") and blk.get("block_type") == "task":
                timetable_repo.delete_block(database, user_id, blk["id"])

    return plan_schedule(
        database,
        user_id,
        AutoPlanRequest(
            start_date=now_utc.date().isoformat(),
            days=days,
            dry_run=False,
            todo_ids=stale_ids or None,
        ),
    )


def get_scheduler_overview(
    database: SqlClient,
    user_id: str,
    start_iso: str | None = None,
    end_iso: str | None = None,
) -> dict[str, Any]:
    """Return expanded timetable blocks, todos, conflicts, and preferences."""
    now_utc = datetime.now(timezone.utc)
    start_dt = parse_dt(start_iso) or datetime.combine(now_utc.date(), time(0, 0), tzinfo=timezone.utc)
    end_dt = parse_dt(end_iso) or (start_dt + timedelta(days=7))

    raw_blocks = timetable_repo.list_blocks(database, user_id, start_dt, end_dt)
    expanded = expand_recurring_blocks(raw_blocks, start_dt, end_dt)
    conflicts = [c.model_dump(mode="json") for c in detect_conflicts(expanded)]
    todos = [t.model_dump(mode="json") for t in todos_repo.list_todos(database, user_id)]
    prefs = timetable_repo.get_preferences(database, user_id).model_dump(mode="json")
    return {
        "start_at": start_dt.isoformat(),
        "end_at": end_dt.isoformat(),
        "blocks": expanded,
        "todos": todos,
        "conflicts": conflicts,
        "preferences": prefs,
    }
