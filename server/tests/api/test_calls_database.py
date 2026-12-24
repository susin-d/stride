"""Calls against the real database: signals, call lists and Twilio's status reports."""

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import event
from sqlalchemy.orm import Session

from app.db import get_db_client
from app.db.session import sync_engine
from app.models import Call, User
from app.repositories import calls as calls_repo
from app.repositories.calls import CallRepository
from tests.support.auth import TEST_USER, headers_for

ME, FRIEND = TEST_USER["uid"], "friend"
NOW = datetime.now(timezone.utc)


@pytest.fixture()
def calls(db):
    """Adds calls between the signed-in user and others."""
    with Session(sync_engine) as session, session.begin():
        for uid in (ME, FRIEND, *(f"person-{i}" for i in range(20))):
            if not session.get(User, uid):
                session.add(User(id=uid, email=f"{uid}@example.com", display_name=uid, combined_accounts=[]))

    def add(call_id, minutes_ago=0, receiver=FRIEND, **values):
        when = NOW - timedelta(minutes=minutes_ago)
        with Session(sync_engine) as session, session.begin():
            row = {"status": "ringing", "messages": [], "created_at": when, "updated_at": when, **values}
            session.add(Call(id=call_id, caller_id=ME, receiver_id=receiver, **row))

    return add


def _status(call_id):
    return CallRepository(get_db_client()).get(call_id)["status"]


def test_every_signal_stays_until_the_other_side_reads_it(auth_client, calls):
    calls("c")
    for kind, payload in (("offer", "sdp"), ("ice-candidate", "1"), ("ice-candidate", "2")):
        answer = auth_client.post("/api/v1/calls/c/signals", json={"type": kind, "payload": payload})
        assert answer.status_code == 200
    seen = auth_client.get("/api/v1/calls/c", headers=headers_for({"uid": FRIEND, "email": "f@example.com"})).json()
    assert [message["payload"] for message in seen["messages"]] == ["sdp", "1", "2"]


def test_only_the_newest_signals_are_kept(calls, monkeypatch):
    monkeypatch.setattr(calls_repo, "MAX_SIGNAL_MESSAGES", 3)
    calls("c")
    repository = CallRepository(get_db_client())
    for number in range(5):
        call = repository.append_signal("c", ME, "ice-candidate", str(number))
    assert [message["payload"] for message in call["messages"]] == ["2", "3", "4"]
    assert repository.append_signal("missing", ME, "offer", "x") is None


def test_recent_calls_are_the_newest_and_take_few_queries(auth_client, calls):
    for number in range(20):
        calls(f"c{number}", minutes_ago=100 - number, receiver=f"person-{number}")
    statements = []
    event.listen(sync_engine, "before_cursor_execute", lambda *args: statements.append(args[2]))
    recent = auth_client.get("/api/v1/calls/recent?limit=5").json()
    assert [call["id"] for call in recent] == ["c19", "c18", "c17", "c16", "c15"]
    assert recent[0]["callee"]["name"] == "person-19"
    assert len([statement for statement in statements if "FROM users" in statement]) == 1


def test_twilio_status_changes_only_its_own_call(client, calls):
    calls("other", external_sid="CA-other")
    calls("mine", minutes_ago=5, external_sid="CA-mine")
    client.post("/api/v1/calls/twilio/status", data={"CallSid": "CA-mine", "CallStatus": "completed"})
    client.post("/api/v1/calls/twilio/status", data={"CallSid": "CA-unknown", "CallStatus": "completed"})
    assert (_status("mine"), _status("other")) == ("ended", "ringing")


def test_unknown_filters_are_refused(calls):
    with pytest.raises(ValueError):
        get_db_client().collection("calls").where("typo", "==", "x").stream()
