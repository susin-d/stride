"""Shared helpers used across the workspace feature-group routes."""

from app.core.cache import cache_invalidate_prefix

DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 50

_WS_OVERVIEW_PREFIX = "workspace:overview"


def invalidate_workspace_overview(user_id: str) -> None:
    cache_invalidate_prefix(f"{_WS_OVERVIEW_PREFIX}:{user_id}")
    cache_invalidate_prefix(f"workspace:calendar:{user_id}")
