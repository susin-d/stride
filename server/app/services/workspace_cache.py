"""Which cached responses show which workspace records."""

from app.core.cache import cache_invalidate_prefix

_CACHES = {
    # The progress of a project and linked timetable blocks follow from tasks
    "todos": ("todos", "workspace:projects", "scheduler:overview", "scheduler:blocks"),
    "milestones": ("milestones", "workspace:projects"),
    "jobs": ("workspace:jobs", "workspace:calendar"),
    "projects": ("workspace:projects", "workspace:calendar"),
    "hackathons": ("hackathons:list", "hackathons:detail", "workspace:calendar"),
    "documents": ("documents",),
    "contacts": ("contacts",),
    "payments": ("payments",),
    "notifications": ("workspace:notifications",),
    "eve_schedules": ("eve:schedules",),
    "timetable": ("scheduler:overview", "scheduler:blocks", "todos"),
    "intake": ("scheduler:intake", "scheduler:overview"),
    "sources": ("scheduler:sources",),
    "watchlist": ("watchlist",),
}


def forget_cached_records(user_id: str, *resources: str) -> None:
    """Drop the cached lists of these resources and the dashboard, so that a change shows on the next read."""
    seen: set[str] = set()
    for resource in resources:
        for prefix in _CACHES.get(resource, ()):
            if prefix not in seen:
                seen.add(prefix)
                cache_invalidate_prefix(f"{prefix}:{user_id}")
    cache_invalidate_prefix(f"workspace:overview:{user_id}")
