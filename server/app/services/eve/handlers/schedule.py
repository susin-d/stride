"""Schedule handlers — single responsibility: Eve automated schedules."""

from app.db import SqlClient
from app.services.user_time import user_zone, with_utc_times
from app.services.workspace_cache import forget_cached_records


def handle_create_eve_schedule(database: SqlClient, user_id: str, arguments: dict) -> tuple[dict, None, dict]:
    from app.repositories.eve_schedules import EveScheduleRepository
    from app.schemas.eve_schedule import EveScheduleCreate

    arguments = with_utc_times(arguments, ("execute_at",), user_zone(database, user_id))
    payload = EveScheduleCreate(
        title=arguments["title"],
        prompt=arguments["prompt"],
        schedule_type=arguments.get("schedule_type", "one_time"),
        action_type=arguments.get("action_type", "chat_prompt"),
        execute_at=arguments.get("execute_at"),
        cron_expression=arguments.get("cron_expression"),
    )
    created = EveScheduleRepository(database, user_id).create(payload)
    forget_cached_records(user_id, "eve_schedules")
    return {"schedule": created, "message": f"Automated schedule '{created['title']}' created."}, None, {"type": "refresh_eve_schedules"}


def handle_list_eve_schedules(database: SqlClient, user_id: str, arguments: dict) -> tuple[dict, None, None]:
    from app.repositories.eve_schedules import EveScheduleRepository

    schedules = EveScheduleRepository(database, user_id).list()
    return {"schedules": schedules, "total": len(schedules)}, None, None


def handle_delete_eve_schedule(database: SqlClient, user_id: str, arguments: dict) -> tuple[dict, None, dict]:
    from app.repositories.eve_schedules import EveScheduleRepository

    deleted = EveScheduleRepository(database, user_id).delete(arguments["schedule_id"])
    if not deleted:
        raise ValueError("Schedule not found.")
    forget_cached_records(user_id, "eve_schedules")
    return {"message": "Schedule deleted."}, None, {"type": "refresh_eve_schedules"}


def handle_plan_timetable(database: SqlClient, user_id: str, arguments: dict) -> tuple[dict, str | None, None]:
    from app.schemas.scheduler import AutoPlanRequest
    from app.services.scheduler import plan_schedule

    req = AutoPlanRequest(
        start_date=arguments.get("start_date"),
        days=int(arguments.get("days") or 7),
        dry_run=bool(arguments.get("dry_run", False)),
    )
    result = plan_schedule(database, user_id, req)
    return result.model_dump(mode="json"), None if req.dry_run else "todos", None


def handle_rebalance_timetable(database: SqlClient, user_id: str, arguments: dict) -> tuple[dict, str, None]:
    from app.services.scheduler import rebalance_schedule

    result = rebalance_schedule(database, user_id, days=int(arguments.get("days") or 7))
    return result.model_dump(mode="json"), "todos", None


def handle_find_free_slots(database: SqlClient, user_id: str, arguments: dict) -> tuple[dict, None, None]:
    from datetime import date, datetime, time, timedelta
    from app.repositories import timetable as timetable_repo
    from app.services.scheduler import busy_intervals, expand_recurring_blocks, find_free_slots

    prefs = timetable_repo.get_preferences(database, user_id)
    target_day = date.fromisoformat(arguments["date"]) if arguments.get("date") else datetime.now(prefs.zone).date()
    win_start = datetime.combine(target_day, time(0, 0), tzinfo=prefs.zone)
    win_end = win_start + timedelta(days=1)
    blocks = timetable_repo.list_blocks(database, user_id, win_start, win_end)
    busy = busy_intervals(expand_recurring_blocks(blocks, win_start, win_end, prefs.zone))
    slots = find_free_slots(busy, target_day, prefs, min_minutes=15)
    return {
        "date": target_day.isoformat(),
        "free_slots": [{"start_at": s.isoformat(), "end_at": e.isoformat()} for s, e in slots],
    }, None, None
