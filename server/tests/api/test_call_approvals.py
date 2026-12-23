"""Eve can never dial a phone number herself: the user approves the call first."""

import pytest
from sqlalchemy.orm import Session

from app.models import Call
from app.repositories import call_approvals
from app.repositories.account_deletion import delete_user_account
from app.repositories.calls import CallRepository
from app.services.eve.dispatcher import dispatch_tool
from app.services.twilio import approvals
from app.services.twilio.client import TwilioError
from tests.support.db import get_sql_client, seed_user

BASE = "/api/v1/calls/approvals"
NUMBER = "+15550000001"


@pytest.fixture(autouse=True)
def dialled(monkeypatch):
    """Numbers that reached Twilio."""
    numbers = []

    def dial(number, twiml_url, status_url):
        numbers.append(number)
        return {"sid": "CA-test"}

    monkeypatch.setattr(approvals, "is_twilio_configured", lambda: True)
    monkeypatch.setattr(approvals, "initiate_twilio_call", dial)
    return numbers


@pytest.fixture()
def api(auth_client):
    seed_user()
    return auth_client


def _ask(name="make_twilio_call", **arguments):
    return dispatch_tool(get_sql_client(), "user-1", name, {"phone_number": NUMBER, **arguments})


def _waiting(api):
    return api.get(BASE).json()


@pytest.mark.parametrize(
    ("name", "arguments", "from_eve"),
    [("make_twilio_call", {"message": "Your table is booked"}, False), ("trigger_eve_call", {"provider": "twilio"}, True)],
)
def test_eves_tools_only_ask(api, dialled, name, arguments, from_eve):
    result, changed, action = _ask(name, **arguments)
    assert (result["called"], result["status"], changed, action) == (False, "waiting_for_approval", "approvals", None)
    assert dialled == []
    assert CallRepository(get_sql_client()).list_recent("user-1", 5) == []
    waiting = _waiting(api)[0]
    assert (waiting["phone_number"], waiting["from_eve"]) == (NUMBER, from_eve)
    # Also without a message the user sees which words will be spoken.
    assert waiting["message"] == result["message"] != ""


def test_approving_dials_once_and_speaks_the_approved_words(api, dialled):
    _ask(message="Your table is booked")
    approval_id = _waiting(api)[0]["id"]
    call = api.post(f"{BASE}/{approval_id}/approve").json()
    assert api.post(f"{BASE}/{approval_id}/approve").status_code == 404
    assert (dialled, _waiting(api)) == ([NUMBER], [])
    with Session(get_sql_client()._sync_engine) as session:
        stored = session.get(Call, call["id"])
        assert (stored.provider, stored.phone_number, stored.external_sid) == ("twilio", NUMBER, "CA-test")
    assert "Your table is booked" in api.get(f"/api/v1/calls/twilio/relay-twiml/{call['id']}").text


def test_a_discarded_call_is_never_placed(api, dialled):
    _ask()
    approval_id = _waiting(api)[0]["id"]
    assert api.delete(f"{BASE}/{approval_id}").status_code == 204
    assert api.post(f"{BASE}/{approval_id}/approve").status_code == 404
    assert dialled == []


def test_nobody_else_can_approve(api, dialled):
    seed_user("user-2", email="user2@example.com")
    other = call_approvals.add_call_approval(get_sql_client(), "user-2", NUMBER, "secret")
    assert _waiting(api) == []
    assert api.post(f"{BASE}/{other.id}/approve").status_code == 404
    assert dialled == []


def test_a_call_that_fails_says_so_and_is_not_tried_again(api, monkeypatch):
    def refuse(*_):
        raise TwilioError("Number not reachable")

    monkeypatch.setattr(approvals, "initiate_twilio_call", refuse)
    _ask()
    failed = api.post(f"{BASE}/{_waiting(api)[0]['id']}/approve")
    assert failed.status_code == 502
    assert "Number not reachable" in failed.json()["detail"]
    assert _waiting(api) == []


@pytest.mark.parametrize("number", ["", "Mum", "5550001", "0155500001"])
def test_impossible_numbers_are_refused(api, number):
    result, changed, _ = _ask(phone_number=number)
    assert result["error"] and changed is None
    assert _waiting(api) == []


def test_calls_inside_the_browser_still_ring_right_away(api, dialled):
    result, _, action = dispatch_tool(get_sql_client(), "user-1", "trigger_eve_call", {})
    assert (result["status"], action["type"]) == ("ringing", "trigger_eve_call")
    assert (dialled, _waiting(api)) == ([], [])


def test_deleting_the_account_removes_waiting_calls(api):
    _ask()
    assert delete_user_account(get_sql_client(), "user-1")
    assert call_approvals.list_call_approvals(get_sql_client(), "user-1") == []
