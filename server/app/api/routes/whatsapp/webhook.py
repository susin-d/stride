"""WhatsApp webhook — receives events from the whatsmeow worker."""

import hashlib
import hmac
import json

from fastapi import APIRouter, BackgroundTasks, Depends, Request
from app.db import SqlClient, get_firestore

from app.core.config import settings
from app.core.errors import bad_request, unauthorized
from app.services.whatsapp import WhatsAppService

router = APIRouter()


def _verify_worker_signature(request: Request, raw_body: bytes):
    secret = getattr(settings, "whatsapp_worker_secret", None)
    if not secret:
        return  # no secret configured → allow (dev)
    provided = request.headers.get("x-worker-signature") or request.headers.get("x-whatsapp-signature") or ""
    expected = hmac.new(secret.encode(), raw_body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(provided.encode(), expected.encode()):
        raise unauthorized("Invalid worker signature.")


@router.post("/webhook")
async def whatsapp_incoming_webhook(request: Request, background_tasks: BackgroundTasks, database: SqlClient = Depends(get_firestore)):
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
