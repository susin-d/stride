"""Concurrent readers of one missing cache entry share a single load."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

_loads: dict[str, asyncio.Task] = {}


def running_load(key: str) -> asyncio.Task | None:
    task = _loads.get(key)
    return task if task and task.get_loop() is asyncio.get_running_loop() else None


def start_load(key: str, load: Callable[[], Awaitable[Any]], store: Callable[[Any], None]) -> asyncio.Task:
    """Run ``load`` in the background and ``store`` what it returns.

    A load that was forgotten meanwhile read its data before a change, so it is not stored.
    """

    async def run() -> Any:
        result = await load()
        if result is not None and _loads.get(key) is asyncio.current_task():
            store(result)
        return result

    def forget(done: asyncio.Task) -> None:
        if _loads.get(key) is done:
            _loads.pop(key, None)

    task = _loads[key] = asyncio.create_task(run())
    task.add_done_callback(forget)
    return task


async def load_once(key: str, load: Callable[[], Awaitable[Any]], store: Callable[[Any], None]) -> Any:
    """Wait for the load of ``key``, starting it unless it is already running."""
    task = running_load(key) or start_load(key, load, store)
    # One reader going away must not cancel the load for the others.
    return await asyncio.shield(task)


def forget_loads(*prefixes: str) -> None:
    """Make later readers start over, because the data has changed."""
    for key in list(_loads):
        if key.startswith(prefixes):
            _loads.pop(key, None)
