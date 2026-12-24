"""Calls between two users, with Eve, or through Twilio."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from app.db.sql.values import utc_now
from app.models import Call, User

EVE_BOT_UID = "eve-bot"
EVE_BOT_IDENTITY = {"uid": EVE_BOT_UID, "name": "Eve AI Assistant", "email": "eve@stride.app"}


def call_participant_identity(session: Session, uid: str) -> dict[str, Any]:
    """Resolve caller or callee participant identity dictionary."""
    if uid == EVE_BOT_UID:
        return dict(EVE_BOT_IDENTITY)
    user = session.get(User, uid)
    if not user:
        return {"uid": uid, "name": uid, "email": ""}
    return {
        "uid": user.id,
        "name": user.name or user.display_name or (user.email or "").split("@")[0] or user.id,
        "email": user.email or "",
    }


def call_snapshot(call: Call, session: Session) -> dict[str, Any]:
    """The call as a dictionary, with who is in it."""
    return {
        "id": call.id,
        "caller": call_participant_identity(session, call.caller_id),
        "callee": call_participant_identity(session, call.receiver_id),
        "caller_id": call.caller_id,
        "receiver_id": call.receiver_id,
        "status": call.status,
        "call_type": call.call_type,
        "mode": call.call_type,
        "provider": call.provider,
        "phone_number": call.phone_number,
        "external_sid": call.external_sid,
        "duration": call.duration,
        "messages": call.messages or [],
        "participants": [call.caller_id, call.receiver_id],
        "created_at": call.created_at.isoformat() if call.created_at else "",
        "updated_at": call.updated_at.isoformat() if call.updated_at else "",
    }


def _load_participants(session: Session, calls: list[Call]) -> list[User]:
    """Fetch everyone in these calls at once. ``session.get`` then finds them without a query each.

    The session only remembers users somebody still refers to, so the caller has to keep the result.
    """
    ids = {uid for call in calls for uid in (call.caller_id, call.receiver_id)} - {EVE_BOT_UID}
    return list(session.scalars(select(User).where(User.id.in_(ids)))) if ids else []


def append_message(session: Session, call_id: str, message: dict[str, Any], keep: int) -> dict[str, Any] | None:
    """Add a message, keeping only the newest ``keep``; returns the call, or None when it does not exist.

    The row is locked: both participants send network candidates at the same time.
    """
    call = session.scalar(select(Call).where(Call.id == call_id).with_for_update())
    if not call:
        return None
    call.messages = [*(call.messages or []), message][-keep:]
    call.updated_at = utc_now()
    session.flush()
    return call_snapshot(call, session)


def get_call(session: Session, call_id: str) -> dict[str, Any] | None:
    call = session.get(Call, call_id)
    return call_snapshot(call, session) if call else None


def find_call_id_by_external_sid(session: Session, sid: str) -> str | None:
    """The id of the call Twilio knows as ``sid``."""
    return session.scalar(select(Call.id).where(Call.external_sid == sid).limit(1))


def list_calls_of_user(session: Session, user_id: str, limit: int, **equals: Any) -> list[dict[str, Any]]:
    """Calls the user made or received, latest first; ``equals`` are columns that must match."""
    statement = (
        select(Call)
        .where(or_(Call.caller_id == user_id, Call.receiver_id == user_id))
        .filter_by(**equals)
        .order_by(Call.updated_at.desc(), Call.id.desc())
        .limit(limit)
    )
    calls = list(session.scalars(statement))
    _participants = _load_participants(session, calls)
    return [call_snapshot(call, session) for call in calls]


def change_status(session: Session, call_id: str, status: str, final: set[str]) -> dict[str, Any] | None:
    """Set the status, unless the call already ended: then it stays as it is."""
    call = session.scalar(select(Call).where(Call.id == call_id).with_for_update())
    if call is None:
        return None
    if call.status not in final:
        call.status = status
        call.updated_at = utc_now()
        session.flush()
    return call_snapshot(call, session)


def mark_missed(session: Session, unanswered_since: datetime, user_id: str | None, limit: int) -> list[dict[str, Any]]:
    """End calls that rang too long, and return them. Two callers never get the same call.

    Without a user this covers everybody's calls inside the app. Twilio reports unanswered phone calls itself.
    """
    stale = select(Call.id).where(Call.status == "ringing", Call.updated_at < unanswered_since)
    if user_id is None:
        stale = stale.where(Call.provider == "in_app")
    else:
        stale = stale.where(or_(Call.caller_id == user_id, Call.receiver_id == user_id))
    statement = (
        update(Call)
        .where(Call.id.in_(stale.limit(limit)), Call.status == "ringing")
        .values(status="missed", updated_at=utc_now())
        .returning(Call.id)
        .execution_options(synchronize_session=False)
    )
    ids = list(session.scalars(statement))
    calls = list(session.scalars(select(Call).where(Call.id.in_(ids)))) if ids else []
    _participants = _load_participants(session, calls)
    return [call_snapshot(call, session) for call in calls]
