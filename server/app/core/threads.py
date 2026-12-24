"""Thread pools: short blocking work (database, files) and slow outside work are kept apart.

``asyncio.to_thread`` uses the event loop's default pool, which has only CPU count + 4 threads. A few
AI replies that take a minute each would then hold up every database read of every user.
"""

import asyncio
import contextvars
import functools
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import ParamSpec, TypeVar

from app.core.config import settings

P = ParamSpec("P")
T = TypeVar("T")

_slow_pool = ThreadPoolExecutor(max_workers=settings.slow_threads, thread_name_prefix="slow")


def use_io_pool() -> None:
    """Give the running event loop a default pool sized for waiting, not for computing."""
    pool = ThreadPoolExecutor(max_workers=settings.io_threads, thread_name_prefix="io")
    asyncio.get_running_loop().set_default_executor(pool)


async def run_slow(function: Callable[P, T], /, *args: P.args, **kwargs: P.kwargs) -> T:
    """``asyncio.to_thread`` for work that can take many seconds: AI, speech, email, git and builds."""
    call = functools.partial(contextvars.copy_context().run, function, *args, **kwargs)
    return await asyncio.get_running_loop().run_in_executor(_slow_pool, call)
