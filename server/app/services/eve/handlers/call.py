"""Call handlers — single responsibility: Eve voice call trigger (dual provider)."""

from app.db import SqlClient


def _ask_for_call(
    database: SqlClient, user_id: str, phone_number: str | None, message: str | None, from_eve: bool = False
) -> tuple[dict, str | None, None]:
    """Only asks the user; the call is placed when they approve it (see services/twilio/approvals.py)."""
    from app.services.approval_events import APPROVALS_RESOURCE
    from app.services.twilio.approvals import InvalidCallError, request_call

    try:
        approval = request_call(database, user_id, phone_number or "", message, from_eve)
    except InvalidCallError as error:
        return {"called": False, "error": str(error)}, None, None
    result = {
        "called": False,
        "status": "waiting_for_approval",
        "phone_number": approval.phone_number,
        "message": approval.message,
        "note": "Not called yet. Tell the user to approve or discard it on the card shown in Stride.",
    }
    return result, APPROVALS_RESOURCE, None


def handle_trigger_eve_call(database: SqlClient, user_id: str, arguments: dict) -> tuple[dict, str | None, dict | None]:
    from app.repositories.calls import CallRepository
    from app.repositories.users import get_user_by_id
    from app.schemas.call import CallUser
    from app.services.notifications import send_call_notification

    # A real phone number is only dialled once the user approves it.
    if arguments.get("provider") == "twilio":
        return _ask_for_call(database, user_id, arguments.get("phone_number"), arguments.get("prompt"), from_eve=True)

    # In-app WebRTC path (default)
    user_record = get_user_by_id(database, user_id) or {"uid": user_id, "display_name": "User", "email": ""}
    callee_user = CallUser(
        uid=user_id,
        name=user_record.get("display_name") or "User",
        email=user_record.get("email") or "",
    )
    repo = CallRepository(database)
    call = repo.create(
        caller=CallUser(uid="eve-bot", name="Eve AI Assistant", email="eve@stride.app"),
        callee=callee_user,
        mode=arguments.get("mode", "audio"),
        provider="in_app",
    )
    send_call_notification(
        database=database,
        target_user_id=user_id,
        title="Incoming Eve Call",
        message="Incoming voice call from Eve AI Assistant",
        notification_type="call_incoming",
        call_id=call["id"],
    )
    return {
        "call_id": call["id"],
        "status": "ringing",
        "provider": "in_app",
        "message": "Eve is initiating a voice call to you now.",
    }, None, {"type": "trigger_eve_call", "call_id": call["id"]}


def handle_make_twilio_call(database: SqlClient, user_id: str, arguments: dict) -> tuple[dict, str | None, None]:
    return _ask_for_call(database, user_id, arguments.get("phone_number"), arguments.get("message"))
