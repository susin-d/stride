"""Which cached responses show which workspace records."""

from app.core.cache import cache_invalidate_prefix

_CACHES = {
    # The progress of a project follows from its tasks
    "todos": ("todos", "workspace:projects"),
    "milestones": ("milestones", "workspace:projects"),
    "jobs": ("workspace:jobs",),
    "projects": ("workspace:projects",),
    "hackathons": ("hackathons:list",),
    "documents": ("documents",),
    "contacts": ("contacts",),
    "payments": ("payments",),
    "notifications": ("workspace:notifications",),
    "eve_schedules": ("eve:schedules",),
}


def forget_cached_records(user_id: str, *resources: str) -> None:
    """Drop the cached lists of these resources and the dashboard, so that a change shows on the next read."""
    for resource in resources:
        for prefix in _CACHES.get(resource, ()):
            cache_invalidate_prefix(f"{prefix}:{user_id}")
    cache_invalidate_prefix(f"workspace:overview:{user_id}")
