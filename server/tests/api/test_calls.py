"""Call endpoints against the real database."""

from unittest.mock import patch

import pytest

from app.repositories.calls import CallRepository
from app.schemas.call import CallUser
from tests.support.auth import TEST_USER
from tests.support.db import get_sql_client, seed_user

ME = TEST_USER["uid"]
FRIEND = "callee-456"


@pytest.fixture()
def people(db):
    seed_user()
    seed_user(uid=FRIEND, email="callee@example.com", display_name="Callee User")


@pytest.fixture()
def call(people):
    """Adds a call and returns its id."""

    def add(caller=ME, callee=FRIEND, status="ringing"):
        repository = CallRepository(get_sql_client())
        users = [CallUser(uid=uid, name=uid, email=f"{uid}@example.com") for uid in (caller, callee)]
        call_id = repository.create(*users, mode="audio")["id"]
        repository.update_status(call_id, status)
        return call_id

    return add


def _start(client, identifier):
    return client.post("/api/v1/calls", json={"callee_identifier": identifier, "mode": "audio"})


def test_starting_a_call_rings_the_other_person(auth_client, people):
    with patch("app.api.routes.calls.send_call_notification") as notify:
        response = _start(auth_client, "callee@example.com")
    assert response.status_code == 201
    started = response.json()
    assert (started["status"], started["mode"]) == ("ringing", "audio")
    assert (started["caller"]["uid"], started["callee"]["uid"]) == (ME, FRIEND)
    sent = notify.call_args.kwargs
    assert (sent["target_user_id"], sent["notification_type"], sent["title"]) == (
        FRIEND, "call_incoming", "Incoming Call"
    )


@pytest.mark.parametrize("identifier, status", [(TEST_USER["email"], 400), ("ghost@example.com", 404)])
def test_calls_to_oneself_or_a_stranger_are_refused(auth_client, people, identifier, status):
    assert _start(auth_client, identifier).status_code == status


def test_only_participants_can_read_a_call(auth_client, call):
    mine, theirs = call(), call(caller="other-a", callee="other-b")
    assert auth_client.get(f"/api/v1/calls/{mine}").json()["id"] == mine
    assert auth_client.get(f"/api/v1/calls/{theirs}").status_code == 403


def test_declining_tells_the_caller(auth_client, call):
    call_id = call(caller=FRIEND, callee=ME)
    with patch("app.api.routes.calls.send_call_notification") as notify:
        response = auth_client.patch(f"/api/v1/calls/{call_id}/status", json={"status": "declined"})
    assert response.json()["status"] == "declined"
    sent = notify.call_args.kwargs
    assert (sent["target_user_id"], sent["notification_type"], sent["title"]) == (
        FRIEND, "call_declined", "Call Declined"
    )


def test_answering_makes_the_call_active(auth_client, call):
    response = auth_client.patch(f"/api/v1/calls/{call(FRIEND, ME)}/status", json={"status": "active"})
    assert response.json()["status"] == "active"


def test_lists_show_the_right_calls(auth_client, call):
    ringing, outgoing, ended = call(FRIEND, ME), call(ME, FRIEND), call(FRIEND, ME, status="ended")
    call("other-a", "other-b")
    recent = auth_client.get("/api/v1/calls/recent").json()
    assert {item["id"] for item in recent} == {ringing, outgoing, ended}
    assert [item["id"] for item in auth_client.get("/api/v1/calls/incoming").json()] == [ringing]
