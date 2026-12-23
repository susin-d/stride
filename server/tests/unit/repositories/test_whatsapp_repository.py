"""WhatsApp repository: ownership, ordering, unread counts and duplicate deliveries."""

from datetime import datetime, timedelta, timezone

import pytest

from app.repositories import whatsapp as repo
from app.repositories.account_deletion import delete_user_account
from app.schemas.whatsapp import WhatsAppMediaAttachment, WhatsAppMessageResponse, WhatsAppSettings
from tests.support.db import get_sql_client, seed_user

GROUP = "123@g.us"
FRIEND = "15550000001@s.whatsapp.net"
START = datetime(2026, 9, 1, 10, 0, tzinfo=timezone.utc)
FILE = "data:image/png;base64,aGVsbG8="


@pytest.fixture()
def database(db):
    for uid in ("a", "b"):
        seed_user(uid=uid, email=f"{uid}@example.com")
    return get_sql_client()


def _message(message_id, chat_id=FRIEND, minutes=0, **values):
    return WhatsAppMessageResponse(
        **{"id": message_id, "chat_id": chat_id, "sender_id": chat_id, "content": message_id,
           "timestamp": START + timedelta(minutes=minutes), "status": "delivered", **values}
    )


def _save(database, user_id, *messages):
    return [repo.save_whatsapp_message(database, user_id, message.chat_id, message) for message in messages]


def _ids(messages):
    return [message.id for message in messages]


def test_two_users_can_share_a_group_and_its_messages(database):
    _save(database, "a", _message("m1", GROUP))
    _save(database, "b", _message("m1", GROUP))
    repo.update_whatsapp_message(database, "a", GROUP, "m1", {"is_starred": True})

    assert repo.delete_whatsapp_message(database, "b", GROUP, "m1")
    assert repo.delete_whatsapp_chat(database, "b", GROUP)

    assert [(m.id, m.is_starred) for m in repo.list_whatsapp_messages(database, "a", GROUP)] == [("m1", True)]
    assert repo.list_whatsapp_messages(database, "b", GROUP) == []


def test_settings_and_session_are_saved(database):
    repo.save_whatsapp_settings(database, "a", WhatsAppSettings(auto_schedule_enabled=False, auto_schedule_include_groups=True))
    repo.save_whatsapp_session(database, "a", connected=True, phone_number="1555")

    saved = repo.get_whatsapp_settings(database, "a")
    assert (saved.auto_schedule_enabled, saved.auto_schedule_include_groups) == (False, True)
    assert repo.get_whatsapp_settings(database, "b").auto_schedule_enabled is True
    assert repo.get_whatsapp_status(database, "a").phone_number == "1555"
    # Read from the table itself: these used to live only in the server's memory.
    from sqlalchemy import text
    from app.db.session import sync_engine

    with sync_engine.connect() as conn:
        assert conn.scalar(text("SELECT COUNT(*) FROM user_settings WHERE user_id = 'a'")) == 2


def test_the_same_message_counts_once(database):
    assert _save(database, "a", _message("m1"), _message("m1")) == [True, False]
    assert repo.get_whatsapp_chat(database, "a", FRIEND).unread_count == 1


def test_unread_counts_incoming_messages_until_the_user_answers(database):
    _save(database, "a", _message("m1"), _message("m2", minutes=1))
    assert repo.get_whatsapp_chat(database, "a", FRIEND).unread_count == 2
    _save(database, "a", _message("m3", minutes=2, is_from_me=True))
    assert repo.get_whatsapp_chat(database, "a", FRIEND).unread_count == 0


def test_an_older_message_does_not_replace_the_preview(database):
    _save(database, "a", _message("new", minutes=10), _message("old"))
    chat = repo.get_whatsapp_chat(database, "a", FRIEND)
    assert (chat.last_message.id, chat.updated_at) == ("new", START + timedelta(minutes=10))


def test_paging_messages_with_equal_times_skips_none(database):
    repo.create_whatsapp_chat(database, "a", FRIEND)
    repo.save_whatsapp_messages(database, "a", [_message(f"m{i}") for i in range(5)])

    seen, before, before_id = [], None, None
    while page := repo.list_whatsapp_messages(database, "a", FRIEND, 2, before, before_id):
        seen = _ids(page) + seen
        before, before_id = page[0].timestamp, page[0].id
    assert seen == [f"m{i}" for i in range(5)]


def test_chats_page_by_last_message_with_pinned_first(database):
    for index in range(4):
        _save(database, "a", _message(f"m{index}", f"{index}@g.us", minutes=index))
    repo.sync_whatsapp_chats(database, "a", [{"id": "contact", "name": "Never wrote"}])
    repo.update_whatsapp_chat(database, "a", "0@g.us", {"is_pinned": True})

    seen, cursor, has_more = [], None, True
    while has_more:
        chats, cursor, has_more = repo.list_whatsapp_chats(database, "a", 2, cursor)
        seen += _ids(chats)
    assert seen == ["0@g.us", "3@g.us", "2@g.us", "1@g.us", "contact"]


def test_a_broken_cursor_is_reported(database):
    with pytest.raises(repo.InvalidCursorError):
        repo.list_whatsapp_chats(database, "a", 2, "bm90LWEtY3Vyc29y")


def test_receipts_only_move_known_messages_forward(database):
    _save(database, "a", _message("m1", is_from_me=True, status="sent"))
    assert repo.update_message_status(database, "a", FRIEND, ["m1", "unknown"], "read") == 1
    assert repo.update_message_status(database, "a", FRIEND, ["m1"], "delivered") == 0
    assert [(m.id, m.status) for m in repo.list_whatsapp_messages(database, "a", FRIEND)] == [("m1", "read")]


def test_deleted_messages_and_chats_do_not_come_back(database):
    _save(database, "a", _message("m1"), _message("m2", minutes=1))
    repo.delete_whatsapp_message(database, "a", FRIEND, "m2")
    assert _save(database, "a", _message("m2", minutes=1)) == [False]
    assert repo.get_whatsapp_chat(database, "a", FRIEND).last_message.id == "m1"

    repo.delete_whatsapp_chat(database, "a", FRIEND)
    repo.sync_whatsapp_chats(database, "a", [{"id": FRIEND, "name": "Friend"}])
    assert _save(database, "a", _message("m1")) == [False]
    assert repo.list_whatsapp_chats(database, "a")[0] == []

    # A message newer than the deletion opens the chat again.
    later = _message("m9").model_copy(update={"timestamp": datetime.now(timezone.utc) + timedelta(minutes=1)})
    assert _save(database, "a", later) == [True]
    assert _ids(repo.list_whatsapp_chats(database, "a")[0]) == [FRIEND]


def test_syncing_again_keeps_stars_and_reactions(database):
    _save(database, "a", _message("m1"))
    repo.update_whatsapp_message(database, "a", FRIEND, "m1", {"is_starred": True})
    repo.add_message_reaction(database, "a", FRIEND, "m1", "👍")
    repo.save_whatsapp_messages(database, "a", [_message("m1")], count_unread=False)

    message = repo.list_whatsapp_messages(database, "a", FRIEND)[0]
    assert message.is_starred
    assert [reaction["emoji"] for reaction in message.reactions] == ["👍"]


def test_files_are_kept_out_of_lists(database):
    _save(database, "a", _message("m1", media=WhatsAppMediaAttachment(type="image", url=FILE)))
    media = repo.list_whatsapp_messages(database, "a", FRIEND)[0].media
    assert (media.url, media.has_data) == ("", True)
    assert repo.get_whatsapp_media_data(database, "a", FRIEND, "m1") == FILE
    assert repo.get_whatsapp_media_data(database, "b", FRIEND, "m1") is None


def test_a_file_that_arrives_after_its_message_is_kept(database):
    _save(database, "a", _message("m1", media=WhatsAppMediaAttachment(type="image")))
    assert _save(database, "a", _message("m1", media=WhatsAppMediaAttachment(type="image", url=FILE))) == [False]
    assert repo.list_whatsapp_messages(database, "a", FRIEND)[0].media.has_data
    assert repo.get_whatsapp_media_data(database, "a", FRIEND, "m1") == FILE


def test_saving_many_messages_takes_few_queries(database):
    from sqlalchemy import event
    from app.db.session import sync_engine

    repo.create_whatsapp_chat(database, "a", FRIEND)
    photo = WhatsAppMediaAttachment(type="image", url=FILE)
    messages = [_message(f"m{i}", minutes=i, media=photo if i % 3 == 0 else None) for i in range(60)]
    queries = []
    count = lambda *args: queries.append(args[2])  # noqa: E731
    event.listen(sync_engine, "before_cursor_execute", count)
    try:
        assert len(repo.save_whatsapp_messages(database, "a", messages)) == 60
        assert repo.save_whatsapp_messages(database, "a", messages) == set()
    finally:
        event.remove(sync_engine, "before_cursor_execute", count)
    assert len(queries) <= 8


def test_deleting_an_account_removes_only_its_messages(database):
    _save(database, "a", _message("m1"))
    _save(database, "b", _message("m1"))
    repo.add_whatsapp_approval(database, "a", FRIEND, "hi")
    repo.add_whatsapp_approval(database, "b", FRIEND, "hi")
    assert delete_user_account(database, "a")
    assert repo.list_whatsapp_approvals(database, "a") == []
    assert len(repo.list_whatsapp_approvals(database, "b")) == 1
    assert repo.list_whatsapp_messages(database, "a", FRIEND) == []
    assert _ids(repo.list_whatsapp_messages(database, "b", FRIEND)) == ["m1"]
