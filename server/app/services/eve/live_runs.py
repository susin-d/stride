"""Live Eve replies - single responsibility: keep a streaming reply running and
replayable, independent of the connection that started it.

Runs live in this process, which matches the single-worker server. If the
process restarts mid-reply, the saved session still holds the user's message."""

import asyncio
import logging
import threading
import time
from collections.abc import AsyncIterator, Callable, Iterator
from typing import Any

logger = logging.getLogger(__name__)

Event = dict[str, Any]

# Finished runs stay replayable for clients whose connection dropped near the end.
_RETENTION_SECONDS = 120

_registry: dict[tuple[str, str], "LiveRun"] = {}
_registry_lock = threading.Lock()


class LiveRun:
    """Ordered event log of one reply that any number of readers can follow."""

    def __init__(self) -> None:
        self._events: list[Event] = []
        self._readers: set[tuple[asyncio.AbstractEventLoop, asyncio.Event]] = set()
        self._lock = threading.Lock()
        self._stop_requested = threading.Event()
        self.finished_at: float | None = None

    @property
    def finished(self) -> bool:
        return self.finished_at is not None

    def request_stop(self) -> None:
        self._stop_requested.set()

    def _notify(self) -> None:
        """Wake every reader. Callers must hold the lock."""
        for loop, wake in self._readers:
            if not loop.is_closed():
                loop.call_soon_threadsafe(wake.set)

    def _publish(self, event: Event) -> None:
        with self._lock:
            self._events.append(event)
            self._notify()

    def _finish(self) -> None:
        with self._lock:
            self.finished_at = time.monotonic()
            self._notify()

    def drive(self, user_id: str, stream: Iterator[Event], on_saved: Callable[[], None]) -> None:
        """Pump the reply to its end. Closing the stream early lets it save the partial text."""
        try:
            for event in stream:
                if event.get("type") == "session":
                    _register(user_id, event["session_id"], self)
                    on_saved()
                self._publish(event)
                if self._stop_requested.is_set() and event.get("type") != "done":
                    break
        except Exception as error:
            logger.error("[Eve Live Run] Unhandled error: %s: %s", type(error).__name__, error, exc_info=True)
            self._publish({"type": "error", "detail": "Eve stream failed unexpectedly."})
        finally:
            try:
                stream.close()
                on_saved()
            finally:
                self._finish()

    async def follow(self, after: int = 0) -> AsyncIterator[Event]:
        """Yield every event past ``after``, then new ones until the reply ends."""
        reader = (asyncio.get_running_loop(), asyncio.Event())
        with self._lock:
            self._readers.add(reader)
        try:
            position = after
            while True:
                reader[1].clear()
                with self._lock:
                    pending, finished = self._events[position:], self.finished
                for event in pending:
                    yield event
                position += len(pending)
                if finished:
                    return
                await reader[1].wait()
        finally:
            with self._lock:
                self._readers.discard(reader)


def _register(user_id: str, session_id: str, run: LiveRun) -> None:
    now = time.monotonic()
    with _registry_lock:
        expired = [
            key for key, item in _registry.items()
            if item.finished_at is not None and now - item.finished_at > _RETENTION_SECONDS
        ]
        for key in expired:
            del _registry[key]
        _registry[(user_id, session_id)] = run


def start_run(user_id: str, stream: Iterator[Event], on_saved: Callable[[], None]) -> LiveRun:
    """Run a reply in the background; ``on_saved`` fires whenever the session changed."""
    run = LiveRun()
    threading.Thread(target=run.drive, args=(user_id, stream, on_saved), daemon=True).start()
    return run


def find_run(user_id: str, session_id: str, include_finished: bool = False) -> LiveRun | None:
    with _registry_lock:
        run = _registry.get((user_id, session_id))
    if run is None or (run.finished and not include_finished):
        return None
    return run
