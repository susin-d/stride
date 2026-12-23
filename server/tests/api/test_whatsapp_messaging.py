"""WhatsApp routes against a fake worker: what the user is told must match what happened."""

import asyncio

import pytest

from app.core.whatsapp_ws_manager import whatsapp_ws_manager
from app.repositories import whatsapp as repo
from app.services.whatsapp import worker_client
from app.services.whatsapp.eve_ai import handle_eve_response
from app.services.whatsapp.worker_client import WorkerError
from tests.support.db import get_sql_client, seed_user

BASE = "/api/v1/whatsapp"
FRIEND = "15550000001@s.whatsapp.net"
PNG = "data:image/png;base64,aGVsbG8="


class FakeWorker:
    """Records calls instead of reaching WhatsApp."""

    def __init__(self):
        self.calls = []
        self.online = True
        self.live = {"connected": False}

    async def call(self, method, path, timeout, json=None):
        self.calls.append((path, json))
        if not self.online:
            raise WorkerError("offline")
        return self.live if path.startswith("status/") else {}

    def sent(self):
        return [json for path, json in self.calls if path == "send"]


@pytest.fixture(autouse=True)
def worker(monkeypatch):
    fake = FakeWorker()
    monkeypatch.setattr(worker_client, "_call", fake.call)
    return fake


@pytest.fixture(autouse=True)
def broadcasts(monkeypatch):
    sent = []

    async def record(user_id, payload):
        sent.append(payload)

    monkeypatch.setattr(whatsapp_ws_manager, "broadcast_to_user", record)
    return sent


@pytest.fixture()
def api(auth_client):
    seed_user()
    return auth_client


def _receive(api, message_id="m1", chat_id=FRIEND, **values):
    event = {"type": "message", "userId": "user-1", "chatId": chat_id, "senderId": chat_id, "messageId": message_id,
             "content": "hello", "senderName": "Friend", "timestamp": "2026-09-01T10:00:00Z", **values}
    return api.post(f"{BASE}/webhook", json=event).json()["status"]


def _messages(api, chat_id=FRIEND):
    return api.get(f"{BASE}/chats/{chat_id}/messages").json()


def test_a_failed_message_says_so_and_can_be_sent_again(api, worker):
    worker.online = False
    failed = api.post(f"{BASE}/send", json={"chat_id": FRIEND, "content": "hi", "media": {"type": "image", "url": PNG}}).json()
    assert failed["status"] == "failed"
    assert _messages(api)[0]["status"] == "failed"

    worker.online = True
    retry = api.post(f"{BASE}/chats/{FRIEND}/messages/{failed['id']}/retry")
    assert retry.json()["status"] == "sent"
    assert _messages(api)[0]["status"] == "sent"
    first, second = worker.sent()
    assert first["messageId"] == second["messageId"] == failed["id"]
    assert second["media"]["dataUri"] == PNG
    # Sent messages are not sent again.
    assert api.post(f"{BASE}/chats/{FRIEND}/messages/{failed['id']}/retry").status_code == 404


def test_replies_carry_the_quoted_message(api, worker):
    _receive(api)
    api.post(f"{BASE}/send", json={"chat_id": FRIEND, "content": "yes", "reply_to_message_id": "m1"})
    assert worker.sent()[0]["quoted"] == {"messageId": "m1", "senderId": FRIEND, "content": "hello"}


def test_receipts_find_messages_sent_from_stride(api):
    sent = api.post(f"{BASE}/send", json={"chat_id": FRIEND, "content": "hi"}).json()
    api.post(f"{BASE}/webhook", json={"type": "receipt_update", "userId": "user-1", "chatId": FRIEND, "messageIds": [sent["id"]], "status": "read"})
    assert _messages(api)[0]["status"] == "read"


def test_a_repeated_delivery_is_stored_and_announced_once(api, broadcasts):
    assert [_receive(api), _receive(api)] == ["processed", "duplicate"]
    assert len(_messages(api)) == 1
    assert [event["type"] for event in broadcasts].count("new_message") == 1


def test_photos_travel_separately_from_the_list(api, broadcasts):
    _receive(api, media={"type": "image", "url": PNG, "mime_type": "image/png", "file_size": 5})
    message = _messages(api)[0]
    assert message["media"]["has_data"] and message["media"]["mimetype"] == "image/png"
    assert PNG not in str(broadcasts) and PNG not in str(message)

    file = api.get(f"{BASE}/chats/{FRIEND}/messages/m1/media")
    assert (file.content, file.headers["content-type"]) == (b"hello", "image/png")
    assert file.headers["x-content-type-options"] == "nosniff"
    assert file.headers["content-disposition"] == "attachment"
    assert api.get(f"{BASE}/chats/{FRIEND}/messages/nope/media").status_code == 404


def test_other_users_cannot_reach_a_message(api, other_user_headers):
    seed_user(uid="user-2", email="user2@example.com")
    _receive(api, media={"type": "image", "url": PNG})
    path = f"{BASE}/chats/{FRIEND}/messages/m1"
    assert api.get(f"{path}/media", headers=other_user_headers).status_code == 404
    assert api.post(f"{path}/star", json={"is_starred": True}, headers=other_user_headers).status_code == 404
    api.delete(path, headers=other_user_headers)
    assert len(_messages(api)) == 1


def test_chat_changes_are_saved(api):
    _receive(api)
    changed = api.patch(f"{BASE}/chats/{FRIEND}", json={"pinned": True, "is_muted": True, "is_archived": True})
    assert changed.status_code == 200
    chat = next(c for c in api.get(f"{BASE}/chats").json()["items"] if c["id"] == FRIEND)
    assert chat["pinned"] and chat["is_muted"] and chat["is_archived"]
    assert api.patch(f"{BASE}/chats/unknown", json={"pinned": True}).status_code == 404

    api.delete(f"{BASE}/chats/{FRIEND}")
    assert FRIEND not in [c["id"] for c in api.get(f"{BASE}/chats").json()["items"]]


def test_a_bad_cursor_is_a_client_error(api):
    assert api.get(f"{BASE}/chats?cursor=bm9wZQ").status_code == 400


def test_eve_welcomes_only_once(api):
    for _ in range(3):
        api.get(f"{BASE}/chats?limit=1")
    assert len(_messages(api, "eve")) == 1


def test_disconnect_never_pretends_to_have_worked(api, worker):
    repo.save_whatsapp_session(get_sql_client(), "user-1", connected=True, phone_number="1555")
    worker.online = False
    assert api.post(f"{BASE}/disconnect").status_code == 503
    assert api.get(f"{BASE}/status").json()["connected"] is True

    worker.online = True
    assert api.post(f"{BASE}/disconnect").status_code == 200
    assert ("disconnect", {"userId": "user-1"}) in worker.calls
    assert api.get(f"{BASE}/status").json()["connected"] is False


def test_details_of_a_chat_do_not_change_its_unread_count(api):
    _receive(api)
    api.post(f"{BASE}/webhook", json={"type": "history_sync", "userId": "user-1", "detailsOnly": True, "chats": [{"id": FRIEND, "name": "Best Friend", "unreadCount": 0}]})
    chat = next(c for c in api.get(f"{BASE}/chats").json()["items"] if c["id"] == FRIEND)
    assert (chat["name"], chat["unread_count"]) == ("Best Friend", 1)


def test_an_unchanged_sync_does_not_make_pages_reload(api, broadcasts):
    event = {"type": "history_sync", "userId": "user-1", "chats": [{"id": FRIEND, "name": "Friend"}]}
    api.post(f"{BASE}/webhook", json=event)
    api.post(f"{BASE}/webhook", json=event)
    assert [e["type"] for e in broadcasts].count("chats_synced") == 1


def test_eve_thinks_without_blocking_other_requests(api, worker, monkeypatch):
    import time

    import app.services.eve as eve

    def slow_answer(**_):
        time.sleep(0.3)
        return "Here you go", None, None

    monkeypatch.setattr(eve, "chat_with_eve", slow_answer)
    _receive(api, content="@eve help")
    worker.calls.clear()

    async def run():
        answer = asyncio.create_task(handle_eve_response(get_sql_client(), "user-1", FRIEND, "@eve help"))
        ticks = 0
        while not answer.done():
            await asyncio.sleep(0.01)
            ticks += 1
        return ticks

    assert asyncio.run(run()) > 5
    waiting = api.get(f"{BASE}/approvals").json()
    assert [(item["content"], item["as_eve"]) for item in waiting] == [("Here you go", True)]


def test_opening_a_chat_again_does_not_ask_the_worker_again(api, worker):
    other = "15550000002@s.whatsapp.net"
    for chat_id in (FRIEND, FRIEND, other):
        _messages(api, chat_id)
    asked = [path for path, _ in worker.calls if path.startswith("messages/")]
    assert asked == [f"messages/user-1/{FRIEND}", f"messages/user-1/{other}"]
