import logging
import threading
import time
from typing import Any

from app.db import get_db_client, SqlClient

from app.core.cache import _get_redis, note_redis_error
from app.repositories.calls import CallRepository
from app.services.eve.schedule_runner import run_due_schedules
from app.services.notifications import cleanup_old_read_notifications
from app.services.payments import send_due_reminders
from app.services.reminders import send_upcoming_block_reminders
from app.services.trash import purge_expired_trash

logger = logging.getLogger(__name__)


def _take_lock(name: str, seconds: int) -> bool:
    """Whether this process should do the work; without Redis there is only one."""
    client = _get_redis()
    if client is None:
        return True
    try:
        return bool(client.set(f"lock:{name}", "1", nx=True, ex=seconds))
    except Exception as error:
        note_redis_error(error)
        return True


class EveSchedulesBackgroundJob:
    """GCP Server Job: Evaluates and executes due Eve schedules & voice calls every 30s."""

    def __init__(self, interval_seconds: int = 30):
        self.interval_seconds = interval_seconds
        self.last_run_ts: float = 0.0

    def should_run(self, current_ts: float) -> bool:
        return (current_ts - self.last_run_ts) >= self.interval_seconds

    def run(self, database: SqlClient, stop_event: threading.Event):
        self.last_run_ts = time.time()
        run_due_schedules(database, stop_event)


class PaymentRemindersBackgroundJob:
    """Reminds users of payments that are due soon, every 15 minutes."""

    def __init__(self, interval_seconds: int = 900):
        self.interval_seconds = interval_seconds
        self.last_run_ts: float = 0.0

    def should_run(self, current_ts: float) -> bool:
        return (current_ts - self.last_run_ts) >= self.interval_seconds

    def run(self, database: SqlClient, stop_event: threading.Event):
        self.last_run_ts = time.time()
        send_due_reminders(database, stop_event)


class TimetableRemindersBackgroundJob:
    """Sends pre-block timetable reminders every 2 minutes, respecting quiet hours."""

    def __init__(self, interval_seconds: int = 120):
        self.interval_seconds = interval_seconds
        self.last_run_ts: float = 0.0

    def should_run(self, current_ts: float) -> bool:
        return (current_ts - self.last_run_ts) >= self.interval_seconds

    def run(self, database: SqlClient, stop_event: threading.Event):
        self.last_run_ts = time.time()
        if not _take_lock("timetable_reminders", 90):
            return
        try:
            send_upcoming_block_reminders(database, stop_event)
        except Exception as err:
            logger.warning("GCP Worker timetable reminders notice: %s", err)


class StaleCallsBackgroundJob:
    """GCP Server Job: Cleans up stuck ringing calls every 15s. Bounded for e2-micro."""

    def __init__(self, interval_seconds: int = 15):
        self.interval_seconds = interval_seconds
        self.last_run_ts: float = 0.0

    def should_run(self, current_ts: float) -> bool:
        return (current_ts - self.last_run_ts) >= self.interval_seconds

    def run(self, database: SqlClient, stop_event: threading.Event):
        self.last_run_ts = time.time()
        if not _take_lock("stale_calls", 20):
            return
        try:
            CallRepository(database).expire_stale_ringing()
        except Exception as err:
            logger.warning("GCP Worker stale calls error: %s", err)


class MaintenanceBackgroundJob:
    """GCP Server Job: Workspace cleanup & maintenance job running hourly. Bounded for e2-micro."""

    def __init__(self, interval_seconds: int = 3600):
        self.interval_seconds = interval_seconds
        self.last_run_ts: float = 0.0

    def should_run(self, current_ts: float) -> bool:
        return (current_ts - self.last_run_ts) >= self.interval_seconds

    def run(self, database: SqlClient, stop_event: threading.Event):
        self.last_run_ts = time.time()
        if not _take_lock("maintenance", 3600):
            return
        try:
            cleanup_old_read_notifications(database, days=30, limit=500)
        except Exception as err:
            logger.warning("GCP Worker maintenance notice: %s", err)
        try:
            purge_expired_trash(database, days=30, limit=500)
        except Exception as err:
            logger.warning("GCP Worker trash purge notice: %s", err)


class ServerBackgroundWorker:
    """Persistent background daemon worker for GCP Server / long-running environments.

    Runs dedicated independent background jobs (EveSchedules, PaymentReminders, StaleCalls, Maintenance)
    each on their own configured cadence and schedule.
    """

    def __init__(
        self,
        jobs: list[Any] | None = None,
        poll_interval: int = 5,
        interval_seconds: int | None = None,
    ):
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self.database: SqlClient | None = None
        self.poll_interval = interval_seconds or poll_interval
        self.jobs = jobs or [
            EveSchedulesBackgroundJob(interval_seconds=30),
            PaymentRemindersBackgroundJob(interval_seconds=900),
            TimetableRemindersBackgroundJob(interval_seconds=120),
            StaleCallsBackgroundJob(interval_seconds=15),
            MaintenanceBackgroundJob(interval_seconds=3600),
        ]

    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._run_loop,
            name="StrideGCPBackgroundWorker",
            daemon=True,
        )
        self._thread.start()
        logger.info("Stride GCP background worker daemon started with %d individual jobs.", len(self.jobs))

    def stop(self, timeout: float = 5.0):
        if not self._thread or not self._thread.is_alive():
            return
        self._stop_event.set()
        self._thread.join(timeout=timeout)
        logger.info("Stride GCP background worker daemon stopped.")

    def _run_loop(self):
        try:
            self.database = get_db_client()
        except Exception as err:
            logger.warning("Worker could not connect to the database on startup: %s", err)

        while not self._stop_event.is_set():
            try:
                self.tick()
            except Exception as err:
                logger.error("Error during GCP worker tick: %s", err, exc_info=True)

            # Sleep in short increments to allow graceful shutdown
            for _ in range(5):
                if self._stop_event.is_set():
                    break
                time.sleep(1)

    def tick(self):
        if not self.database:
            try:
                self.database = get_db_client()
            except Exception:
                return

        now = time.time()
        for job in self.jobs:
            if self._stop_event.is_set():
                break
            if job.should_run(now):
                try:
                    job.run(self.database, self._stop_event)
                except Exception as err:
                    logger.error("Error running GCP background job %s: %s", job.__class__.__name__, err)


# Global singleton worker for server application lifetime
server_worker = ServerBackgroundWorker()
