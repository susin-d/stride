import logging
import os
import threading
from datetime import datetime, timedelta, timezone
import firebase_admin
from firebase_admin import credentials, messaging

from app.core.cache import cache_invalidate_prefix
from app.core.config import settings

logger = logging.getLogger(__name__)

# Token rejection codes that mean the device token is no longer valid.
PRUNABLE_CODES = {"UNREGISTERED", "INVALID_ARGUMENT", "NOT_FOUND", "MISMATCH_SENDER_ID"}

_fcm_lock = threading.Lock()
_fcm_init_attempted = False


def _build_fcm_credential() -> credentials.Base | None:
    if settings.firebase_project_id and settings.firebase_client_email and settings.firebase_private_key:
        private_key = settings.firebase_private_key.replace("\\n", "\n")
        info = {
            "type": settings.firebase_type or "service_account",
            "project_id": settings.firebase_project_id,
            "private_key_id": settings.firebase_private_key_id or "",
            "private_key": private_key,
            "client_email": settings.firebase_client_email,
            "client_id": settings.firebase_client_id or "",
            "auth_uri": settings.firebase_auth_uri,
            "token_uri": settings.firebase_token_uri,
            "auth_provider_x509_cert_url": settings.firebase_auth_provider_cert_url,
            "client_x509_cert_url": settings.firebase_client_cert_url or "",
        }
        return credentials.Certificate(info)

    cred_path = settings.google_application_credentials
    if cred_path and os.path.isfile(cred_path):
        return credentials.Certificate(cred_path)

    return None


def init_fcm() -> firebase_admin.App | None:
    """Initialize the default Firebase Admin app once from Settings, if configured."""
    global _fcm_init_attempted
    try:
        return firebase_admin.get_app()
    except ValueError:
        pass

    with _fcm_lock:
        try:
            return firebase_admin.get_app()
        except ValueError:
            pass

        if _fcm_init_attempted:
            return None
        _fcm_init_attempted = True

        try:
            cred = _build_fcm_credential()
            if cred is None:
                logger.info("Firebase credentials not configured; FCM push notifications disabled.")
                return None
            app = firebase_admin.initialize_app(cred)
            logger.info(
                "Firebase Cloud Messaging initialized (project=%s).",
                app.project_id or settings.firebase_project_id or "unknown",
            )
            return app
        except Exception as exc:
            logger.warning("Failed to initialize Firebase Cloud Messaging: %s", exc)
            return None


def _get_fcm_app() -> firebase_admin.App | None:
    return init_fcm()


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
        from app.repositories import devices

        registered = devices.list_devices(database, target_user_id)
        tokens = [d["token"] for d in registered if d.get("token")]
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
            invalid_tokens = set(push_result.get("invalid_tokens") or [])
            if invalid_tokens:
                for device in registered:
                    if device.get("token") in invalid_tokens:
                        devices.remove_device(database, target_user_id, device["id"])
    except Exception as exc:
        logger.info("Push notification not dispatched for call (%s): %s", notification_type, exc)

    return {"notification": created, "push_result": push_result}


def cleanup_old_read_notifications(database, days: int = 30, limit: int = 500) -> int:
    """Delete read notifications older than ``days`` days (bounded by ``limit``)."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    from app.repositories.notifications import delete_old_read_notifications

    return delete_old_read_notifications(database, cutoff, limit)

