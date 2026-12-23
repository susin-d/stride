"""The user's say over the phone calls Eve places.

Eve has no way to dial a number herself. She can only leave a request here; the call is
placed when the signed-in user approves it through the API.
"""

import asyncio
import re
from typing import List, Optional

from app.core.config import settings
from app.db import SqlClient
from app.repositories import call_approvals
from app.repositories.calls import CallRepository
from app.repositories.users import get_user_by_id
from app.schemas.call import CallApprovalResponse, CallUser
from app.services.approval_events import announce
from app.services.notifications import send_call_notification
from app.services.prompts import DEFAULT_CALL_GREETING
from app.services.twilio.client import TwilioError, initiate_twilio_call, is_twilio_configured

_PHONE_NUMBER = re.compile(r"\+[1-9]\d{7,14}")
_MAX_MESSAGE_LENGTH = 500
_LOCAL_SERVER = "http://127.0.0.1:8000"
_EVE = CallUser(uid="eve-bot", name="Eve AI Assistant", email="eve@stride.app")


class InvalidCallError(ValueError):
    """Eve asked for a call that could never be placed."""


def request_call(
    database: SqlClient, user_id: str, phone_number: str, message: Optional[str] = None, from_eve: bool = False
) -> CallApprovalResponse:
    """Ask the user to approve a call. Nothing is dialled."""
    if not is_twilio_configured():
        raise InvalidCallError("Twilio is not configured. Set TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_PHONE_NUMBER.")
    number = re.sub(r"[\s().-]", "", phone_number or "")
    if not _PHONE_NUMBER.fullmatch(number):
        raise InvalidCallError("Give the phone number with its country code, for example +14155551234.")
    # Shortened here, so the user approves exactly the words that are spoken.
    words = (message or "").strip()[:_MAX_MESSAGE_LENGTH] or DEFAULT_CALL_GREETING
    return call_approvals.add_call_approval(database, user_id, number, words, from_eve)


async def list_waiting(database: SqlClient, user_id: str) -> List[CallApprovalResponse]:
    return await asyncio.to_thread(call_approvals.list_call_approvals, database, user_id)


def _place_call(database: SqlClient, user_id: str, approval: CallApprovalResponse) -> dict:
    record = get_user_by_id(database, user_id) or {}
    user = CallUser(uid=user_id, name=record.get("display_name") or "User", email=record.get("email") or "")
    number = approval.phone_number
    if approval.from_eve:
        caller, callee = _EVE, user
    else:
        caller, callee = user, CallUser(uid=f"phone:{number}", name=number, email="")
    calls = CallRepository(database)
    call = calls.create(caller=caller, callee=callee, mode="audio", provider="twilio", phone_number=number)
    # The first "say" message is what Twilio speaks when the call is answered.
    opening = {"id": "say", "from_uid": caller.uid, "type": "say", "payload": approval.message, "created_at": call["created_at"]}
    calls.append_message(call["id"], opening)
    base = f"{(settings.twilio_callback_base_url or '').rstrip('/') or _LOCAL_SERVER}/api/v1/calls/twilio"
    try:
        started = initiate_twilio_call(number, f"{base}/relay-twiml/{call['id']}", f"{base}/status")
    except TwilioError:
        calls.update_status(call["id"], "missed")
        raise
    if sid := started.get("sid"):
        calls.set_external_sid(call["id"], sid)
    send_call_notification(
        database=database,
        target_user_id=user_id,
        title="Incoming Eve Call (Twilio)" if approval.from_eve else "Twilio Call Initiated",
        message=f"Calling {number} via Twilio",
        notification_type="call_incoming",
        call_id=call["id"],
    )
    return {**call, "external_sid": sid, "messages": [opening]}


async def approve(database: SqlClient, user_id: str, approval_id: str) -> Optional[dict]:
    """Place a waiting call; returns None when it is no longer waiting. Raises TwilioError when it fails."""
    approval = await asyncio.to_thread(call_approvals.take_call_approval, database, user_id, approval_id)
    if not approval:
        return None
    await announce(user_id)
    return await asyncio.to_thread(_place_call, database, user_id, approval)


async def discard(database: SqlClient, user_id: str, approval_id: str) -> bool:
    """Drop a waiting call; returns False when it is no longer waiting."""
    approval = await asyncio.to_thread(call_approvals.take_call_approval, database, user_id, approval_id)
    if approval:
        await announce(user_id)
    return approval is not None
