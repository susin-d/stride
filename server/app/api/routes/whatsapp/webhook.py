"""WhatsApp webhook — receives events from the whatsmeow worker."""

import hashlib
import hmac
import json

from fastapi import APIRouter, BackgroundTasks, Depends, Request
from app.db import SqlClient
from app.core.dependencies import resolve_db_client

from app.core.config import settings
from app.core.errors import bad_request, service_unavailable, unauthorized
from app.services.whatsapp import WhatsAppService

router = APIRouter()


def _verify_worker_signature(request: Request, raw_body: bytes):
    secret = settings.whatsapp_worker_secret
    if not secret:
        if settings.app_env == "production":
            # Anybody could send messages in the user's name, and Eve acts on those
            raise service_unavailable("WHATSAPP_WORKER_SECRET is not set on the server.")
        return
    provided = request.headers.get("x-worker-signature") or request.headers.get("x-whatsapp-signature") or ""
    expected = hmac.new(secret.encode(), raw_body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(provided.encode(), expected.encode()):
        raise unauthorized("Invalid worker signature.")


@router.post("/webhook")
async def whatsapp_incoming_webhook(request: Request, background_tasks: BackgroundTasks, database: SqlClient = Depends(resolve_db_client)):
    raw = await request.body()
    _verify_worker_signature(request, raw)
    try:
        payload = json.loads(raw) if raw else {}
    except json.JSONDecodeError as error:
        raise bad_request("Invalid JSON payload.") from error
    if not isinstance(payload, dict):
        payload = {}

    result, new_message = await WhatsAppService.handle_event(database, payload)
    if new_message:
        background_tasks.add_task(WhatsAppService.follow_up, database, new_message)
    return result
