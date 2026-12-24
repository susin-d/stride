"""Rows of one user: the rules all tables share, and the settings store."""

from datetime import datetime, timezone

import pytest

from app.db.sql.documents import DOCUMENTS
from app.db.sql.todos import TODOS
from app.db.sql.values import json_safe, parse_time
from app.models import Todo
from app.repositories.settings import load_setting, save_setting
from app.repositories.user_rows import UserRows
from tests.support.db import get_sql_client, seed_user


@pytest.fixture(autouse=True)
def users(db):
    for uid in ("me", "stranger"):
        seed_user(uid=uid, email=f"{uid}@example.com")


@pytest.fixture()
def todos():
    return UserRows(get_sql_client(), TODOS, "me")


def test_only_known_fields_are_written(todos):
    row = todos.create({"title": "a", "user_id": "someone", "deleted": True, "nonsense": 1, "priority": None})
    assert (todos.get(row["id"])["title"], row["priority"]) == ("a", "medium")
    assert UserRows(get_sql_client(), TODOS, "someone").list() == []


def test_times_may_be_text_and_may_be_cleared(todos):
    row = todos.create({"title": "a", "scheduled_start": "2026-08-25T10:00:00Z"})
    assert row["scheduled_start"].startswith("2026-08-25T10:00:00")
    assert todos.update(row["id"], {"scheduled_start": None})["scheduled_start"] is None


def test_lists_filter_sort_and_limit(todos):
    for title, completed in (("b", False), ("c", True), ("a", False)):
        todos.create({"title": title, "completed": completed})
    by_title = {"order_by": "title", "descending": False}
    assert [row["title"] for row in todos.list(**by_title)] == ["a", "b", "c"]
    assert [row["title"] for row in todos.list(completed=False, **by_title)] == ["a", "b"]
    assert [row["title"] for row in todos.list(limit=1, **by_title)] == ["a"]
    with pytest.raises(ValueError):
        todos.list(typo=1)


def test_pages_skip_nothing_when_times_are_equal(todos):
    when = datetime(2026, 1, 1, tzinfo=timezone.utc)
    ids = [todos.create({"title": str(number)})["id"] for number in range(5)]
    with get_sql_client().transaction() as session:
        for row_id in ids:
            session.get(Todo, row_id).created_at = when
    seen, cursor, more = [], None, True
    while more:
        rows, cursor, more = todos.page(cursor, 2)
        seen += [row["id"] for row in rows]
    assert seen == sorted(ids, reverse=True)


def test_a_page_can_follow_a_row_deleted_meanwhile(todos):
    for number in range(3):
        todos.create({"title": str(number)})
    first, cursor, _ = todos.page(None, 1)
    todos.soft_delete(first[0]["id"])
    rest, _, more = todos.page(cursor, 5)
    assert (len(rest), more) == (2, False)


def test_users_do_not_see_or_change_each_others_rows(todos):
    row_id = todos.create({"title": "mine"})["id"]
    stranger = UserRows(get_sql_client(), TODOS, "stranger")
    assert stranger.get(row_id) is None
    assert stranger.update(row_id, {"title": "x"}) is None
    assert not (stranger.soft_delete(row_id) or stranger.restore(row_id) or stranger.delete(row_id))
    with pytest.raises(PermissionError):
        stranger.save(row_id, {"title": "x"})
    assert todos.get(row_id)["title"] == "mine"


def test_deleted_rows_are_hidden_until_restored(todos):
    row_id = todos.create({"title": "a"})["id"]
    assert todos.soft_delete(row_id)
    assert (todos.get(row_id), todos.list(), todos.update(row_id, {"title": "b"})) == (None, [], None)
    assert todos.restore(row_id) and todos.get(row_id)["title"] == "a"
    assert [todos.delete(row_id), todos.delete(row_id)] == [True, False]


def test_api_names_reach_their_columns():
    documents = UserRows(get_sql_client(), DOCUMENTS, "me")
    saved = documents.save("d", {"name": "CV", "category": "Work", "type": "PDF", "size": "1 MB", "url": "u"})
    assert (saved["title"], saved["folder"], saved["doc_type"], saved["size_label"]) == ("CV", "Work", "PDF", "1 MB")
    assert documents.save("d", {"name": "CV 2"})["category"] == "Work"


def test_settings_keep_what_they_are_not_given():
    database = get_sql_client()
    assert load_setting(database, "me", "s") is None
    save_setting(database, "me", "s", {"a": 1, "when": datetime(2026, 1, 1)})
    saved = save_setting(database, "me", "s", {"b": 2})
    assert (saved["a"], saved["b"], saved["when"]) == (1, 2, "2026-01-01T00:00:00")
    assert load_setting(database, "me", "s") == saved
    assert "a" not in save_setting(database, "me", "s", {"b": 3}, replace=True)


def test_values():
    assert json_safe({"a": [datetime(2026, 1, 1), (1, "x")]}) == {"a": ["2026-01-01T00:00:00", [1, "x"]]}
    assert parse_time("2026-08-25") == datetime(2026, 8, 25, tzinfo=timezone.utc)
    assert (datetime.now(timezone.utc) - parse_time("not a date")).total_seconds() < 5
