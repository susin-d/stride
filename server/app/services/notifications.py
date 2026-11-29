import logging
from datetime import datetime, timedelta, timezone
import firebase_admin
from firebase_admin import messaging

from app.core.cache import cache_invalidate_prefix

logger = logging.getLogger(__name__)

# Token rejection codes that mean the device token is no longer valid.
PRUNABLE_CODES = {"UNREGISTERED", "INVALID_ARGUMENT", "NOT_FOUND", "MISMATCH_SENDER_ID"}


def _get_fcm_app() -> firebase_admin.App | None:
    try:
        return firebase_admin.get_app()
    except Exception:
        return None


def send_push_notification(
    device_token: str,
    title: str,
    body: str,
    data: dict[str, str] | None = None,
) -> str:
    app = _get_fcm_app()
    if not app:
        logger.debug("Firebase messaging app not initialized; skipping push notification.")
        return ""
    message = messaging.Message(
        notification=messaging.Notification(
            title=title,
            body=body,
        ),
        data=data or {},
        token=device_token,
    )
    response = messaging.send(message, app=app)
    logger.info("Successfully sent GCM push notification ID: %s", response)
    return response


def incomplete_tokens(device_tokens: list[str], batch_response) -> list[str]:
    """Return the device tokens that FCM rejected as permanently invalid."""
    invalid = []
    for index, result in enumerate(batch_response.responses):
        if index >= len(device_tokens):
            break
        if result.exception and result.exception.code in PRUNABLE_CODES:
            invalid.append(device_tokens[index])
    return invalid


def send_multicast_notification(
    device_tokens: list[str],
    title: str,
    body: str,
    data: dict[str, str] | None = None,
) -> dict:
    if not device_tokens:
        return {"success_count": 0, "failure_count": 0, "invalid_tokens": []}

    app = _get_fcm_app()
    if not app:
        logger.debug("Firebase messaging app not initialized; skipping push notification.")
        return {"success_count": 0, "failure_count": 0, "invalid_tokens": []}
    message = messaging.MulticastMessage(
        notification=messaging.Notification(
            title=title,
            body=body,
        ),
        data=data or {},
        tokens=device_tokens,
    )
    batch_response = messaging.send_each_for_multicast(message, app=app)
    invalid_tokens = incomplete_tokens(device_tokens, batch_response)
    logger.info(
        "GCM multicast sent: %d succeeded, %d failed",
        batch_response.success_count,
        batch_response.failure_count,
    )
    return {
        "success_count": batch_response.success_count,
        "failure_count": batch_response.failure_count,
        "invalid_tokens": invalid_tokens,
    }


def send_call_notification(
    database,
    target_user_id: str,
    title: str,
    message: str,
    notification_type: str = "call_incoming",
    call_id: str | None = None,
) -> dict:
    """Store workspace notification and attempt FCM push to registered user devices."""
    created = None
    try:
        from app.repositories.notifications import NotificationRepository
        repo = NotificationRepository(database, target_user_id)
        created = repo.create(type=notification_type, title=title, message=message)
        cache_invalidate_prefix(f"workspace:notifications:{target_user_id}")
        cache_invalidate_prefix(f"workspace:notifications:list:{target_user_id}")
        cache_invalidate_prefix(f"workspace:overview:{target_user_id}")
    except Exception as exc:
        logger.warning("Could not persist workspace notification for user %s: %s", target_user_id, exc)

    push_result = None
    try:
        docs = list(database.collection("users").document(target_user_id).collection("devices").stream())
        tokens = [doc.to_dict().get("token") for doc in docs if doc.to_dict().get("token")]
        if tokens:
            data = {"type": notification_type}
            if call_id:
                data["call_id"] = call_id
            push_result = send_multicast_notification(
                device_tokens=tokens,
                title=title,
                body=message,
                data=data,
            )
    except Exception as exc:
        logger.info("Push notification not dispatched for call (%s): %s", notification_type, exc)

    return {"notification": created, "push_result": push_result}


def cleanup_old_read_notifications(database, days: int = 30, limit: int = 500) -> int:
    """Delete read notifications older than ``days`` days (bounded by ``limit``)."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    if hasattr(database, "_sync_engine"):
        from sqlalchemy import select
        from sqlalchemy.orm import Session
        from app.models import Notification

        with Session(database._sync_engine) as session:
            stmt = (
                select(Notification)
                .where(Notification.read == True, Notification.created_at < cutoff)  # noqa: E712
                .limit(limit)
            )
            rows = session.scalars(stmt).all()
            for row in rows:
                session.delete(row)
            if rows:
                session.commit()
            return len(rows)
    return 0

