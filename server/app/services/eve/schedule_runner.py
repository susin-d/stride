"""Runs what users planned for Eve: a prompt, or a call from her."""

import logging
import threading
from typing import Any

from app.core.cache import cache_invalidate_prefix
from app.db import SqlClient
from app.repositories.calls import CallRepository
from app.repositories.eve_schedules import EveScheduleRepository, list_all_due_schedules
from app.repositories.users import get_user_by_id
from app.schemas.call import CallUser
from app.services.eve.chat import chat_with_eve
from app.services.notifications import send_call_notification

logger = logging.getLogger(__name__)

SCHEDULES_CACHE_PREFIX = "eve:schedules"
_EVE = CallUser(uid="eve-bot", name="Eve AI Assistant", email="eve@stride.app")


def forget_schedule_list(user_id: str) -> None:
    cache_invalidate_prefix(f"{SCHEDULES_CACHE_PREFIX}:{user_id}")


def run_schedule(database: SqlClient, user: dict[str, Any], schedule: dict[str, Any]) -> None:
    title, prompt = schedule["title"], schedule["prompt"]
    if schedule["action_type"] != "voice_call":
        message = {"role": "user", "content": f"[Automated Schedule: {title}] {prompt}"}
        chat_with_eve(database=database, user=user, messages=[message])
        return
    callee = CallUser(
        uid=user["uid"], name=user.get("display_name") or user.get("name") or "User", email=user.get("email") or ""
    )
    call = CallRepository(database).create(caller=_EVE, callee=callee, mode="audio")
    send_call_notification(
        database=database,
        target_user_id=user["uid"],
        title=f"Incoming Eve Call ({title})",
        message=prompt,
        notification_type="call_incoming",
        call_id=call["id"],
    )


def _report_failure(database: SqlClient, schedule: dict[str, Any]) -> None:
    again = "It runs again at its next time." if schedule["schedule_type"] == "recurring" else "It will not run again."
    send_call_notification(
        database=database,
        target_user_id=schedule["user_id"],
        title=f"Scheduled task failed: {schedule['title']}",
        message=f"Eve could not finish this scheduled task. {again}",
        notification_type="system",
    )


def run_due_schedules(database: SqlClient, stop_event: threading.Event | None = None) -> dict[str, Any]:
    """Run everything that is due. Safe to call from several processes at the same time.

    A schedule moves on to its next time before it runs. So no second process picks it up, and one that
    fails waits for its next time, where it used to run again every 30 seconds.
    """
    due = list_all_due_schedules(database)
    executed, errors = 0, []
    for schedule in due:
        if stop_event is not None and stop_event.is_set():
            break
        user_id, schedule_id = schedule["user_id"], schedule["id"]
        try:
            if not EveScheduleRepository(database, user_id).claim(schedule):
                continue
            user = get_user_by_id(database, user_id) or {"uid": user_id, "display_name": "User", "email": ""}
            run_schedule(database, user, schedule)
            executed += 1
            logger.info("Ran schedule %s for user %s.", schedule_id, user_id)
        except Exception as error:  # noqa: BLE001 - one schedule must not stop the others
            logger.exception("Schedule %s of user %s failed", schedule_id, user_id)
            errors.append({"schedule_id": schedule_id, "error": type(error).__name__})
            _report_failure(database, schedule)
        finally:
            forget_schedule_list(user_id)
    return {"job": "eve_schedules", "due_count": len(due), "executed_count": executed, "errors": errors}
