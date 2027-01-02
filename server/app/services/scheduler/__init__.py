"""Scheduler service package — public facade."""

from app.services.scheduler.conflicts import busy_intervals, detect_conflicts, expand_recurring_blocks, parse_dt
from app.services.scheduler.planner import (
    find_free_slots,
    get_scheduler_overview,
    plan_schedule,
    rebalance_schedule,
)
from app.services.scheduler.preferences import save_preferences
from app.services.scheduler.task_blocks import (
    create_block,
    delete_block,
    delete_task,
    restore_and_get_task,
    restore_task,
    update_block,
    update_task,
)

__all__ = [
    "busy_intervals",
    "create_block",
    "delete_block",
    "delete_task",
    "detect_conflicts",
    "expand_recurring_blocks",
    "find_free_slots",
    "get_scheduler_overview",
    "parse_dt",
    "plan_schedule",
    "rebalance_schedule",
    "restore_and_get_task",
    "restore_task",
    "save_preferences",
    "update_block",
    "update_task",
]
