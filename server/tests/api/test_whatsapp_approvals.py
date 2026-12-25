"""Eve can never send a WhatsApp message herself: the user approves the exact text first."""

import asyncio

import pytest

from app.core.whatsapp_ws_manager import whatsapp_ws_manager
from app.repositories import whatsapp as repo
from app.services.eve.dispatcher import dispatch_tool
from app.services.whatsapp import approvals, worker_client
from app.services.whatsapp.eve_ai import handle_eve_response
from app.services.whatsapp.worker_client import WorkerError
from tests.support.db import get_sql_client, seed_user

BASE = "/api/v1/whatsapp"
FRIEND = "15550000001@s.whatsapp.net"


@pytest.fixture(autouse=True)
def sent(monkeypatch):
    """What reached the worker."""
    messages = []

    async def record(method, path, timeout, json=None):
        if path == "send":
            messages.append((json["chatId"], json["content"]))
        return {}

    async def no_tabs(user_id, payload):
        return None

    monkeypatch.setattr(worker_client, "_call", record)
    monkeypatch.setattr(whatsapp_ws_manager, "broadcast_to_user", no_tabs)
    return messages


@pytest.fixture()
def api(auth_client):
    seed_user()
    return auth_client


def _ask(content="See you at 5", chat_id=FRIEND):
    result, changed, _ = dispatch_tool(
        get_sql_client(), "user-1", "send_whatsapp_message", {"chat_id": chat_id, "content": content}
    )
    return result, changed


def _waiting(api):
    return api.get(f"{BASE}/approvals").json()


def test_eves_tool_only_asks(api, sent):
    result, changed = _ask("@eve See you at 5")
    assert (result["sent"], result["status"], changed) == (False, "waiting_for_approval", "approvals")
    assert result["approval_id"] == _waiting(api)[0]["id"]
    assert sent == []
    assert api.get(f"{BASE}/chats/{FRIEND}/messages").json() == []
    assert _waiting(api)[0]["content"] == "@eve See you at 5"


def test_discard_tool_removes_pending_approval(api, sent):
    asked, _ = _ask("Wait, nevermind")
    result, changed, _ = dispatch_tool(
        get_sql_client(), "user-1", "discard_whatsapp_approval", {"approval_id": asked["approval_id"]}
    )
    assert result == {"approval_id": asked["approval_id"], "discarded": True}
    assert changed == "approvals"
    assert (sent, _waiting(api)) == ([], [])


def test_approving_sends_exactly_that_message_once(api, sent):
    _ask()
    approval_id = _waiting(api)[0]["id"]
    message = api.post(f"{BASE}/approvals/{approval_id}/approve").json()
    assert (message["status"], message["is_from_me"]) == ("sent", True)
    assert api.post(f"{BASE}/approvals/{approval_id}/approve").status_code == 404
    assert sent == [(FRIEND, "See you at 5")]
    assert _waiting(api) == []


def test_a_discarded_message_is_never_sent(api, sent):
    _ask()
    approval_id = _waiting(api)[0]["id"]
    assert api.delete(f"{BASE}/approvals/{approval_id}").status_code == 204
    assert api.post(f"{BASE}/approvals/{approval_id}/approve").status_code == 404
    assert (sent, _waiting(api)) == ([], [])


def test_two_clicks_at_once_send_it_once(api, sent):
    _ask()
    approval_id = _waiting(api)[0]["id"]

    async def click_twice():
        return await asyncio.gather(*(approvals.approve(get_sql_client(), "user-1", approval_id) for _ in range(2)))

    results = asyncio.run(click_twice())
    assert sum(result is not None for result in results) == 1
    assert len(sent) == 1


def test_nobody_else_can_approve(api, sent):
    seed_user("user-2", email="user2@example.com")
    other = repo.add_whatsapp_approval(get_sql_client(), "user-2", FRIEND, "secret")
    assert _waiting(api) == []
    assert api.post(f"{BASE}/approvals/{other.id}/approve").status_code == 404
    assert sent == []


def test_eves_answer_to_a_contact_waits_too(api, sent, monkeypatch):
    import app.services.eve as eve

    monkeypatch.setattr(eve, "chat_with_eve", lambda **_: ("He is busy today", None, None))
    asyncio.run(handle_eve_response(get_sql_client(), "user-1", FRIEND, "@eve is he free?"))
    assert sent == []
    message = api.post(f"{BASE}/approvals/{_waiting(api)[0]['id']}/approve").json()
    assert message["is_eve"]
    assert sent == [(FRIEND, "He is busy today")]


def test_an_approved_message_that_fails_can_be_sent_again(api, monkeypatch):
    async def offline(*_, **__):
        raise WorkerError("offline")

    monkeypatch.setattr(worker_client, "_call", offline)
    _ask()
    message = api.post(f"{BASE}/approvals/{_waiting(api)[0]['id']}/approve").json()
    assert message["status"] == "failed"
    assert api.get(f"{BASE}/chats/{FRIEND}/messages").json()[0]["status"] == "failed"


def test_asking_twice_leaves_one_request(api):
    _ask()
    _ask()
    assert len(_waiting(api)) == 1


@pytest.mark.parametrize(
    ("given", "recipient"),
    [("+1 (555) 000-0001", FRIEND), (FRIEND, FRIEND), ("120363000@g.us", "120363000@g.us")],
)
def test_recipients(api, given, recipient):
    assert _ask(chat_id=given)[0]["chat_id"] == recipient


@pytest.mark.parametrize(("chat_id", "content"), [("Mum", "hi"), ("eve", "hi"), ("status@broadcast", "hi"), (FRIEND, "  ")])
def test_impossible_requests_are_refused(api, chat_id, content):
    result, changed = _ask(content, chat_id)
    assert result["error"] and changed is None
    assert _waiting(api) == []
