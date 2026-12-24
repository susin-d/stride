"""Call records and WebRTC signaling.

A call belongs to exactly two participants. They exchange signals by appending short messages to the
call, and poll ``GET /calls/{call_id}`` for new ones.
"""

import logging
import uuid
from datetime import datetime, timedelta, timezone

from app.db import SqlClient
from app.db.sql import calls as calls_sql
from app.models import Call
from app.schemas.call import CallUser

CALL_STATUSES = {"ringing", "active", "declined", "ended", "missed"}
# Terminal states may not transition again — prevents the missed-vs-accept
# race where the stale-ring expirer marks missed exactly as the callee accepts.
TERMINAL_STATUSES = {"declined", "ended", "missed"}
SIGNAL_TYPES = {"offer", "answer", "ice-candidate"}
MAX_SIGNAL_MESSAGES = 200
MISSED_AFTER = timedelta(seconds=45)
MAX_MISSED_PER_RUN = 200

logger = logging.getLogger(__name__)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class CallRepository:
    def __init__(self, database: SqlClient):
        self._database = database

    def create(
        self,
        caller: CallUser,
        callee: CallUser,
        mode: str,
        provider: str = "in_app",
        phone_number: str | None = None,
        external_sid: str | None = None,
    ) -> dict:
        with self._database.transaction() as session:
            call = Call(
                id=uuid.uuid4().hex,
                caller_id=caller.uid,
                receiver_id=callee.uid,
                call_type=mode,
                status="ringing",
                provider=provider,
                phone_number=phone_number,
                external_sid=external_sid,
            )
            session.add(call)
            session.flush()
            # The names as given: a caller by phone has no account to look them up in.
            return {
                **calls_sql.call_snapshot(call, session),
                "caller": caller.model_dump(),
                "callee": callee.model_dump(),
            }

    def _change(self, call_id: str, **values: str) -> None:
        with self._database.transaction() as session:
            call = session.get(Call, call_id)
            if call:
                for name, value in values.items():
                    setattr(call, name, value)

    def set_external_sid(self, call_id: str, sid: str) -> None:
        self._change(call_id, external_sid=sid)

    def set_phone_number(self, call_id: str, phone: str) -> None:
        self._change(call_id, phone_number=phone)

    def find_by_external_sid(self, sid: str) -> str | None:
        """The id of the call Twilio knows as ``sid``."""
        with self._database.transaction() as session:
            return calls_sql.find_call_id_by_external_sid(session, sid)

    def append_message(self, call_id: str, message: dict) -> dict | None:
        """Add a message (e.g. a Twilio Say prompt); returns the call with all its messages."""
        with self._database.transaction() as session:
            return calls_sql.append_message(session, call_id, message, keep=MAX_SIGNAL_MESSAGES)

    def append_signal(self, call_id: str, from_uid: str, signal_type: str, payload: str) -> dict | None:
        """Add a WebRTC signal; returns the call with all its messages."""
        if signal_type not in SIGNAL_TYPES:
            raise ValueError(f"Unknown signal type '{signal_type}'.")
        return self.append_message(
            call_id,
            {
                "id": uuid.uuid4().hex,
                "from_uid": from_uid,
                "type": signal_type,
                "payload": payload,
                "created_at": _now_iso(),
            },
        )

    def get(self, call_id: str) -> dict | None:
        with self._database.transaction() as session:
            return calls_sql.get_call(session, call_id)

    def expire_stale_ringing(self, uid: str | None = None) -> int:
        """Mark calls nobody answered as missed and tell the callee; returns how many.

        For one user, or without ``uid`` for everybody.
        """
        with self._database.transaction() as session:
            missed = calls_sql.mark_missed(
                session, datetime.now(timezone.utc) - MISSED_AFTER, uid, MAX_MISSED_PER_RUN
            )
        for call in missed:
            self._notify_missed(call)
        return len(missed)

    def _notify_missed(self, call: dict) -> None:
        from app.services.notifications import send_call_notification

        try:
            send_call_notification(
                database=self._database,
                target_user_id=call["callee"]["uid"],
                title="Missed Call",
                message=f"Missed {call['mode']} call from {call['caller']['name']}",
                notification_type="call_missed",
                call_id=call["id"],
            )
        except Exception as error:
            logger.warning("Could not report missed call %s: %s", call["id"], error)

    def update_status(self, call_id: str, status: str) -> dict | None:
        """Returns the call; one that already ended keeps its status."""
        if status not in CALL_STATUSES:
            raise ValueError(f"Unknown call status '{status}'.")
        with self._database.transaction() as session:
            return calls_sql.change_status(session, call_id, status, TERMINAL_STATUSES)

    def list_recent(self, uid: str, limit: int) -> list[dict]:
        with self._database.transaction() as session:
            return calls_sql.list_calls_of_user(session, uid, limit)

    def list_incoming(self, uid: str, limit: int = 10) -> list[dict]:
        with self._database.transaction() as session:
            return calls_sql.list_calls_of_user(session, uid, limit, status="ringing", receiver_id=uid)
