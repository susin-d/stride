"""AI Timetable Auto-Planner & Day Rebalancer."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from typing import Any

from app.db import SqlClient
from app.repositories import intake as intake_repo
from app.repositories import timetable as timetable_repo
from app.repositories import todos as todos_repo
from app.schemas.scheduler import (
    AutoPlanRequest,
    AutoPlanResponse,
    PlannedSlot,
    SchedulerPreferences,
    TimetableBlockCreate,
)
from app.services.scheduler.conflicts import (
    busy_intervals,
    detect_conflicts,
    expand_recurring_blocks,
    merge_intervals,
    parse_dt,
)
from app.services.scheduler.task_blocks import create_block, delete_block, is_over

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

    def at(clock: time) -> datetime:
        """That time of the user's day."""
        return datetime.combine(day, clock, tzinfo=prefs.zone).astimezone(timezone.utc)

    day_start, day_end = at(work_s), at(work_e)
    if day_end <= day_start:
        day_end = day_start + timedelta(hours=8)

    if window == "morning":
        return day_start, min(day_end, at(time(12, 30)))
    if window == "afternoon":
        return max(day_start, at(time(12, 0))), min(day_end, at(time(17, 0)))
    if window == "evening":
        return max(day_start, at(time(17, 0))), day_end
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
    if day == now_utc.astimezone(prefs.zone).date() and now_utc > day_start:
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
        if days_left < 0:
            urgency = 140
        elif days_left == 0:
            urgency = 125
        elif days_left == 1:
            urgency = 110
        else:
            urgency = max(15, 100 - days_left * 10)
    else:
        urgency = 10
    return (-urgency, -prio, str(getattr(todo, "created_at", "") or ""))


def _build_reason(
    priority: str,
    preferred_window: str,
    matched_window: bool,
    best_fit_short: bool,
    due_date: date | None,
    ref_day: date | None,
) -> str:
    parts: list[str] = []
    prio_label = priority.lower()
    if prio_label in ("urgent", "high"):
        parts.append(f"{prio_label.capitalize()} priority")
    if due_date and ref_day:
        days_left = (due_date - ref_day).days
        if days_left < 0:
            parts.append("overdue")
        elif days_left == 0:
            parts.append("due today")
        elif days_left == 1:
            parts.append("due tomorrow")
    if matched_window and preferred_window != "any":
        parts.append(f"matched {preferred_window} window")
    elif best_fit_short:
        parts.append("best-fit gap to protect deep work")
    else:
        parts.append("next open focus slot")
    return " · ".join(parts)


def _place_in_slots(
    free_by_day: dict[date, list[tuple[datetime, datetime]]],
    days_order: list[date],
    duration_min: int,
    preferred_window: str,
    prefs: SchedulerPreferences,
    due_date: date | None,
    priority: str = "medium",
    ref_day: date | None = None,
) -> tuple[datetime, datetime, str] | None:
    needed = timedelta(minutes=duration_min)
    prefer_best_fit = duration_min <= 30 and priority.lower() not in ("urgent", "high")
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
            fitting: list[tuple[int, datetime, datetime, float]] = []
            for idx, (s, e) in enumerate(slots):
                cand_start = max(s, w_start) if pass_idx == 0 else s
                cand_end = cand_start + needed
                limit_end = min(e, w_end) if pass_idx == 0 else e
                if cand_end <= limit_end:
                    avail_secs = (limit_end - cand_start).total_seconds()
                    fitting.append((idx, cand_start, cand_end, avail_secs))
            if not fitting:
                continue
            # Quick tasks take the tightest fitting gap (best-fit) to preserve long deep-work blocks;
            # high/urgent or longer tasks take the earliest open slot (or widest in the window).
            chosen_idx, cand_start, cand_end, _ = (
                min(fitting, key=lambda item: item[3]) if prefer_best_fit else fitting[0]
            )
            s, e = slots[chosen_idx]
            new_slots = list(slots)
            new_slots.pop(chosen_idx)
            if cand_start > s:
                new_slots.insert(chosen_idx, (s, cand_start))
                chosen_idx += 1
            buffer_end = cand_end + timedelta(minutes=prefs.buffer_minutes)
            if buffer_end < e:
                new_slots.insert(chosen_idx, (buffer_end, e))
            free_by_day[day] = new_slots
            reason = _build_reason(
                priority=priority,
                preferred_window=preferred_window,
                matched_window=pass_idx == 0,
                best_fit_short=prefer_best_fit and len(fitting) > 1,
                due_date=due_date,
                ref_day=ref_day,
            )
            return cand_start, cand_end, reason
    return None


def _midnight(day: date, prefs: SchedulerPreferences) -> datetime:
    return datetime.combine(day, time(0, 0), tzinfo=prefs.zone).astimezone(timezone.utc)


def is_movable(block: dict[str, Any]) -> bool:
    return block["block_type"] == "task" and not block["locked"] and block["status"] != "completed"


def _tasks_to_plan(
    open_todos: list[Any], blocks: list[dict[str, Any]], target_ids: set[str] | None, now: datetime
) -> list[Any]:
    """The tasks asked for, or all that have no time yet; never those the user pinned to a time."""
    with_block = {block["todo_id"] for block in blocks}
    pinned = {block["todo_id"] for block in blocks if block["locked"] and not is_over(block, now)}

    def wanted(todo: Any) -> bool:
        if target_ids is not None:
            return todo.id in target_ids
        # A planned task whose block is gone has no time either
        return todo.scheduled_start is None or (todo.auto_scheduled and todo.id not in with_block)

    return [todo for todo in open_todos if not todo.locked and todo.id not in pinned and wanted(todo)]


def plan_schedule(
    database: SqlClient,
    user_id: str,
    request: AutoPlanRequest,
) -> AutoPlanResponse:
    """Pack unscheduled todos into free timetable slots without overwriting locked blocks.

    A task that is asked for by id moves: its new block replaces the one it had.
    """
    now = datetime.now(timezone.utc)
    with database.batch_transaction(user_id):
        prefs = timetable_repo.get_preferences(database, user_id)
        today = now.astimezone(prefs.zone).date()
        start_day = date.fromisoformat(request.start_date) if request.start_date else today
        # The week on screen may have begun already; days that are over cannot be planned
        days_order = [day for i in range(request.days) if (day := start_day + timedelta(days=i)) >= today]
        window_start = _midnight(start_day, prefs)
        window_end = _midnight(start_day + timedelta(days=request.days), prefs)

        all_blocks = timetable_repo.list_blocks(database, user_id)
        target_ids = set(request.todo_ids) if request.todo_ids else None
        candidates = _tasks_to_plan(todos_repo.list_open_todos(database, user_id), all_blocks, target_ids, now)
        candidate_ids = {todo.id for todo in candidates}
        replaced = {
            todo_id: [b for b in all_blocks if b["todo_id"] == todo_id and is_movable(b)] for todo_id in candidate_ids
        }
        replaced_ids = {block["id"] for blocks in replaced.values() for block in blocks}

        kept_blocks = [block for block in all_blocks if block["id"] not in replaced_ids]
        busy = busy_intervals(expand_recurring_blocks(kept_blocks, window_start, window_end, prefs.zone))
        free_by_day = {day: find_free_slots(busy, day, prefs, min_minutes=15) for day in days_order}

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
                priority=str(getattr(todo, "priority", "medium")),
                ref_day=today,
            )
            if not placed:
                unscheduled.append(todo.id)
                continue

            slot_start, slot_end, reason = placed
            block_id: str | None = None
            if not request.dry_run:
                for block in replaced[todo.id]:
                    timetable_repo.delete_block(database, user_id, block["id"])
                created_block = create_block(
                    database,
                    user_id,
                    TimetableBlockCreate(
                        title=todo.title[: timetable_repo.TITLE_LENGTH],
                        block_type="task",
                        start_at=slot_start,
                        end_at=slot_end,
                        todo_id=todo.id,
                        source=timetable_repo.PLANNER_SOURCE,
                        metadata={"priority": getattr(todo, "priority", "medium"), "reason": reason},
                    ),
                )
                block_id = created_block["id"]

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
        conflicts = detect_conflicts(expand_recurring_blocks(all_after, window_start, window_end, prefs.zone))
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
    with database.batch_transaction(user_id):
        stale_ids: list[str] = []
        for todo in todos_repo.list_open_todos(database, user_id):
            if getattr(todo, "locked", False):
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
                if blk.get("todo_id") in stale_set and is_movable(blk):
                    delete_block(database, user_id, blk["id"])

        return plan_schedule(
            database,
            user_id,
            AutoPlanRequest(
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
    include_intake: bool = False,
) -> dict[str, Any]:
    """Return expanded timetable blocks, open todos, conflicts, preferences, and optional pending intake."""
    with database.batch_transaction(user_id):
        prefs = timetable_repo.get_preferences(database, user_id)
        today = datetime.now(prefs.zone).date()
        start_dt = parse_dt(start_iso) or _midnight(today, prefs)
        end_dt = parse_dt(end_iso) or (start_dt + timedelta(days=7))

        raw_blocks = timetable_repo.list_blocks(database, user_id, start_dt, end_dt)
        open_todos = todos_repo.list_open_todos(database, user_id)
        raw_intake = intake_repo.list_intake_items(database, user_id, "pending", 50) if include_intake else None

    expanded = expand_recurring_blocks(raw_blocks, start_dt, end_dt, prefs.zone)
    conflicts = [c.model_dump(mode="json") for c in detect_conflicts(expanded)]
    todos = [t.model_dump(mode="json") for t in open_todos]
    result: dict[str, Any] = {
        "start_at": start_dt.isoformat(),
        "end_at": end_dt.isoformat(),
        "blocks": expanded,
        "todos": todos,
        "conflicts": conflicts,
        "preferences": prefs.model_dump(mode="json"),
    }
    if raw_intake is not None:
        result["pending_intake"] = [
            item.model_dump(mode="json") if hasattr(item, "model_dump") else item
            for item in raw_intake
        ]
    return result
