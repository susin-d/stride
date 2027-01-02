import hmac
import logging
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, Header, Query
from app.db import get_db_client, SqlClient
from app.core.dependencies import resolve_db_client

from app.core.config import settings
from app.core.errors import internal, unauthorized
from app.repositories.calls import CallRepository
from app.services.eve.schedule_runner import run_due_schedules
from app.services.notifications import cleanup_old_read_notifications
from app.services.payments import send_due_reminders
from app.services.reminders import send_upcoming_block_reminders
from app.services.trash import purge_expired_trash

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/cron")


async def _verify_cron_secret(
    authorization: str | None = Header(None),
    secret: str | None = Query(None),
):
    expected_secret = settings.cron_secret
    if not expected_secret:
        raise internal("Cron secret not configured.")
    provided = secret or (authorization.removeprefix("Bearer ").strip() if authorization else None) or ""
    if not hmac.compare_digest(provided.encode(), expected_secret.encode()):
        raise unauthorized("Invalid or missing cron authorization.")
    return True


def run_stale_calls_cleanup_job(database: SqlClient) -> dict[str, Any]:
    """Mark calls nobody answered as missed."""
    cleaned_count = 0
    errors = []
    try:
        cleaned_count = CallRepository(database).expire_stale_ringing()
    except Exception as err:
        logger.error("Failed to clean up stale calls: %s", err)
        errors.append(str(err))

    return {
        "job": "stale_calls_cleanup",
        "cleaned_count": cleaned_count,
        "errors": errors,
    }


def run_daily_maintenance_job(database: SqlClient) -> dict[str, Any]:
    """General daily workspace maintenance and cleanup. Bounded 500."""
    cleaned_notifications = 0
    purged_trash = 0
    errors = []
    try:
        cleaned_notifications = cleanup_old_read_notifications(database, days=30, limit=500)
    except Exception as err:
        logger.warning("Daily maintenance notice: %s", err)
        errors.append(str(err))
    try:
        purged_trash = purge_expired_trash(database, days=30, limit=500)
    except Exception as err:
        logger.warning("Daily trash purge notice: %s", err)
        errors.append(str(err))

    return {
        "job": "daily_maintenance",
        "cleaned_notifications": cleaned_notifications,
        "purged_trash": purged_trash,
        "errors": errors,
    }


@router.api_route("/process-jobs", methods=["GET", "POST"])
@router.api_route("/run-all", methods=["GET", "POST"])
@router.api_route("/execute-schedules", methods=["GET", "POST"])
def process_all_serverless_jobs(
    database: SqlClient = Depends(resolve_db_client),
    authorized: bool = Depends(_verify_cron_secret),
):
    """Unified Vercel Serverless Cron Endpoint.

    Executes all scheduled batch jobs (schedules execution, payment reminders, stale call cleanup,
    and daily maintenance) inside one single invocation to comply with Vercel Hobby
    plan daily cron job limits.
    """
    schedules_result = run_due_schedules(database)
    reminders_result = send_due_reminders(database)
    timetable_reminders_result = send_upcoming_block_reminders(database)
    calls_result = run_stale_calls_cleanup_job(database)
    maintenance_result = run_daily_maintenance_job(database)

    return {
        "status": "ok",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "jobs": {
            "eve_schedules": schedules_result,
            "payment_reminders": reminders_result,
            "timetable_reminders": timetable_reminders_result,
            "stale_calls": calls_result,
            "daily_maintenance": maintenance_result,
        },
    }
