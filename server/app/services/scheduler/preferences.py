"""Saving the scheduler preferences, and what depends on them."""

from app.core.cache import cache_delete, cache_invalidate_prefix
from app.db import SqlClient
from app.repositories import timetable as timetable_repo
from app.schemas.scheduler import SchedulerPreferences
from app.services.eve_schedules import replan_recurring


def save_preferences(database: SqlClient, user_id: str, preferences: SchedulerPreferences) -> SchedulerPreferences:
    with database.batch_transaction(user_id):
        previous_zone = timetable_repo.get_preferences(database, user_id).zone
        saved = timetable_repo.save_preferences(database, user_id, preferences)
        if saved.zone != previous_zone:
            replan_recurring(database, user_id)
    cache_invalidate_prefix(f"scheduler:preferences:{user_id}")
    cache_invalidate_prefix(f"scheduler:overview:{user_id}")
    cache_delete(f"scheduler:tz:{user_id}")
    return saved
