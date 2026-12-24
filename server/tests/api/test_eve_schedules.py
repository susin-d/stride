"""API tests: Eve's schedules run at the time they name, in the user's time zone."""

from datetime import datetime, timedelta, timezone

import pytest

from app.db import get_db_client
from app.repositories.eve_schedules import EveScheduleRepository
from app.services.eve.dispatcher import dispatch_tool
from app.services.eve_schedules import mark_executed

URL = "/api/v1/eve/schedules"
USER = "user-1"


def _use_zone(client, name: str) -> None:
    assert client.put("/api/v1/scheduler/preferences", json={"timezone": name}).status_code == 200


def _add(client, **values):
    body = {"title": "Brief", "prompt": "Brief me", "schedule_type": "recurring", "cron_expression": "0 9 * * *"}
    return client.post(URL, json=body | values)


def _next(schedule: dict) -> datetime:
    return datetime.fromisoformat(schedule["next_run_at"])


def _only(client) -> dict:
    [schedule] = client.get(URL).json()["schedules"]
    return schedule


@pytest.fixture
def client(auth_client):
    _use_zone(auth_client, "Asia/Kolkata")
    return auth_client


def test_daily_schedule_runs_at_the_local_hour(client):
    run = _next(_add(client).json())
    assert f"{run:%H:%M}" == "03:30"
    assert timedelta() < run - datetime.now(timezone.utc) <= timedelta(days=1)


def test_after_a_run_the_next_one_is_at_the_same_hour(client):
    schedule = _add(client).json()
    EveScheduleRepository(get_db_client(), USER).update(schedule["id"], {"next_run_at": datetime(2020, 1, 1, 17, 23)})
    done = mark_executed(get_db_client(), USER, schedule["id"])
    assert (f"{_next(done):%H:%M}", done["enabled"]) == ("03:30", True)
    assert _next(done) > datetime.now(timezone.utc)


def test_new_expression_and_new_zone_move_the_next_run(client):
    schedule = _add(client).json()
    changed = client.patch(f"{URL}/{schedule['id']}", json={"cron_expression": "0 18 * * *"}).json()
    assert f"{_next(changed):%H:%M}" == "12:30"
    _use_zone(client, "Asia/Tokyo")
    assert f"{_next(_only(client)):%H:%M}" == "09:00"


@pytest.mark.parametrize("expression", ["every day", "0 25 * * *", "0 9 31 2 *", None])
def test_unreadable_expression_is_refused(client, expression):
    refused = _add(client, cron_expression=expression)
    assert refused.status_code == 422
    assert "cron expression" in refused.json()["detail"]
    assert client.get(URL).json()["schedules"] == []
    schedule = _add(client).json()
    assert client.patch(f"{URL}/{schedule['id']}", json={"cron_expression": expression}).status_code == 422


def test_old_unreadable_schedule_can_be_turned_off_and_does_not_repeat(client):
    repository = EveScheduleRepository(get_db_client(), USER)
    values = {"title": "Old", "prompt": "Old", "schedule_type": "recurring", "cron_expression": "every day"}
    first, second = (repository.create(values)["id"] for _ in range(2))
    assert client.patch(f"{URL}/{first}", json={"enabled": False}).json()["enabled"] is False
    done = mark_executed(get_db_client(), USER, second)
    assert (done["enabled"], done["next_run_at"]) == (False, None)


def test_turned_on_again_it_does_not_run_at_once(client):
    schedule = _add(client).json()
    client.patch(f"{URL}/{schedule['id']}", json={"enabled": False})
    EveScheduleRepository(get_db_client(), USER).update(schedule["id"], {"next_run_at": datetime(2020, 1, 1)})
    assert _next(client.patch(f"{URL}/{schedule['id']}", json={"enabled": True}).json()) > datetime.now(timezone.utc)


def test_one_time_schedule_keeps_its_time(client):
    schedule = _add(client, schedule_type="one_time", cron_expression=None, execute_at="2099-01-05T09:00:00Z").json()
    assert f"{_next(schedule):%Y-%m-%d %H:%M}" == "2099-01-05 09:00"


def test_eve_adds_a_weekday_schedule_in_local_time(client):
    result, _, _ = dispatch_tool(get_db_client(), USER, "create_eve_schedule", {
        "title": "Call", "prompt": "Call me", "schedule_type": "recurring", "cron_expression": "0 9 * * 1-5",
    })
    run = _next(result["schedule"])
    assert f"{run:%H:%M}" == "03:30" and run.weekday() < 5
