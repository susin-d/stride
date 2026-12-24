"""Running what users planned for Eve."""

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy.orm import Session

from app.db.session import sync_engine
from app.models import EveSchedule
from app.repositories.eve_schedules import EveScheduleRepository, list_all_due_schedules
from app.repositories.notifications import NotificationRepository
from app.schemas.eve_schedule import EveScheduleCreate
from app.services.eve import schedule_runner
from app.services.eve_schedules import claim_due, create_schedule
from tests.support.db import get_sql_client, seed_user

UID = "user-1"


@pytest.fixture
def add(db):
    seed_user(uid=UID, email="user@example.com")

    def add_due(schedule_id, **fields):
        due = datetime.now(timezone.utc) - timedelta(minutes=5)
        with Session(sync_engine) as session:
            session.add(EveSchedule(id=schedule_id, user_id=UID, title="Brief", prompt="Go", next_run_at=due, **fields))
            session.commit()

    return add_due


@pytest.fixture
def chats(monkeypatch):
    seen = []
    monkeypatch.setattr(schedule_runner, "chat_with_eve", lambda **call: seen.append(call["messages"][0]["content"]))
    return seen


def _get(schedule_id):
    return EveScheduleRepository(get_sql_client(), UID).get(schedule_id)


def test_a_failing_schedule_does_not_repeat_at_once(add, monkeypatch):
    calls = []

    def fail(**call):
        calls.append(call)
        raise RuntimeError("provider is down")

    monkeypatch.setattr(schedule_runner, "chat_with_eve", fail)
    add("daily", schedule_type="recurring", cron_expression="0 9 * * *")
    add("once", schedule_type="one_time")

    result = schedule_runner.run_due_schedules(get_sql_client())
    assert schedule_runner.run_due_schedules(get_sql_client())["due_count"] == 0
    assert len(calls) == 2
    assert result["executed_count"] == 0
    assert "provider is down" not in str(result)
    assert datetime.fromisoformat(_get("daily")["next_run_at"]).replace(tzinfo=timezone.utc) > datetime.now(timezone.utc)
    assert _get("once")["enabled"] is False


def test_the_user_hears_about_a_failure(add, monkeypatch):
    def fail(**_):
        raise RuntimeError

    monkeypatch.setattr(schedule_runner, "chat_with_eve", fail)
    add("once", schedule_type="one_time")
    schedule_runner.run_due_schedules(get_sql_client())
    notifications, _, _ = NotificationRepository(get_sql_client(), UID).list_page(None, 10)
    assert [n["title"] for n in notifications] == ["Scheduled task failed: Brief"]


def test_two_processes_run_a_schedule_once(add, chats):
    add("once", schedule_type="one_time")
    seen_by_both = list_all_due_schedules(get_sql_client())
    assert claim_due(get_sql_client(), seen_by_both[0]) is True
    assert claim_due(get_sql_client(), seen_by_both[0]) is False


def test_one_failure_does_not_stop_the_others(add, monkeypatch):
    ran = []

    def chat(messages, **_):
        if "Bad" in messages[0]["content"]:
            raise RuntimeError
        ran.append(messages)

    monkeypatch.setattr(schedule_runner, "chat_with_eve", chat)
    add("good", schedule_type="one_time")
    with Session(sync_engine) as session:
        session.add(
            EveSchedule(id="bad", user_id=UID, title="Bad", prompt="Go", next_run_at=datetime(2020, 1, 1, tzinfo=timezone.utc))
        )
        session.commit()
    assert schedule_runner.run_due_schedules(get_sql_client())["executed_count"] == 1
    assert len(ran) == 1


def test_a_weekly_expression_is_weekly(db):
    seed_user(uid=UID, email="user@example.com")
    payload = EveScheduleCreate(title="Week", prompt="Go", schedule_type="recurring", cron_expression="0 9 * * 1")
    next_run = datetime.fromisoformat(create_schedule(get_sql_client(), UID, payload)["next_run_at"])
    assert (next_run.weekday(), next_run.hour, next_run.minute) == (0, 9, 0)


@pytest.mark.parametrize("expression", ["*/0 * * * *", "every monday"])
def test_the_api_refuses_an_unusable_expression(auth_client, db, expression):
    payload = {"title": "x", "prompt": "y", "schedule_type": "recurring", "cron_expression": expression}
    assert auth_client.post("/api/v1/eve/schedules", json=payload).status_code == 422


def test_running_now_reports_a_missing_provider(auth_client, db, monkeypatch):
    monkeypatch.setattr("app.services.eve.chat.any_provider_available", lambda: False)
    created = auth_client.post("/api/v1/eve/schedules", json={"title": "x", "prompt": "y"}).json()
    assert auth_client.post(f"/api/v1/eve/schedules/{created['id']}/run").status_code == 503
