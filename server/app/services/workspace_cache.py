"""Which cached responses show which workspace records."""

from app.core.cache import cache_invalidate_prefix

_CACHES = {
    "todos": "todos",
    "jobs": "workspace:jobs",
    "projects": "workspace:projects",
    "hackathons": "hackathons:list",
    "documents": "documents",
    "notifications": "workspace:notifications",
    "eve_schedules": "eve:schedules",
}


def forget_cached_records(user_id: str, *resources: str) -> None:
    """Drop the cached lists of these resources and the dashboard, so that a change shows on the next read."""
    for resource in resources:
        if resource in _CACHES:
            cache_invalidate_prefix(f"{_CACHES[resource]}:{user_id}")
    cache_invalidate_prefix(f"workspace:overview:{user_id}")
