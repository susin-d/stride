"""API tests: a task and its timetable block stay in step, whichever of the two is changed."""

from datetime import datetime, timedelta, timezone

import pytest


def _next_monday() -> datetime:
    today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    return today + timedelta(days=7 - today.weekday())


@pytest.fixture()
def planner(auth_client):
    return _Planner(auth_client)


class _Planner:
    def __init__(self, client):
        self.client = client
        self.monday = _next_monday()

    def add_task(self, title="Write report", **fields):
        return self.client.post("/api/v1/todos", json={"title": title, **fields}).json()["id"]

    def plan(self, **options):
        body = {"start_date": self.monday.date().isoformat(), "days": 5, **options}
        res = self.client.post("/api/v1/scheduler/plan", json=body)
        assert res.status_code == 200, res.text
        return res.json()["planned"]

    def blocks(self):
        return self.client.get("/api/v1/scheduler/blocks").json()

    def task(self, task_id):
        return self.client.get(f"/api/v1/todos/{task_id}").json()


def test_moving_a_block_moves_the_task(planner):
    task_id = planner.add_task()
    block_id = planner.plan()[0]["block_id"]
    start = planner.monday.replace(hour=15)
    changes = {"start_at": start.isoformat(), "end_at": (start + timedelta(minutes=30)).isoformat()}
    assert planner.client.patch(f"/api/v1/scheduler/blocks/{block_id}", json=changes).status_code == 200
    assert planner.task(task_id)["scheduled_start"].startswith(start.strftime("%Y-%m-%dT15:00"))


def test_a_task_can_be_planned_again_after_its_block_is_deleted(planner):
    task_id = planner.add_task()
    block_id = planner.plan()[0]["block_id"]
    planner.client.delete(f"/api/v1/scheduler/blocks/{block_id}")
    assert planner.task(task_id)["scheduled_start"] is None
    assert [slot["todo_id"] for slot in planner.plan()] == [task_id]


def test_a_task_that_lost_its_block_earlier_is_planned_again(planner, db):
    """Tasks left behind by the old behaviour: a planned time, but no block."""
    task_id = planner.add_task(scheduled_start=planner.monday.isoformat(), auto_scheduled=True)
    assert [slot["todo_id"] for slot in planner.plan()] == [task_id]


def test_finishing_reopening_and_renaming_a_task_changes_its_block(planner):
    task_id = planner.add_task()
    planner.plan()
    url = f"/api/v1/todos/{task_id}"
    planner.client.patch(url, json={"completed": True})
    assert [b["status"] for b in planner.blocks()] == ["completed"]
    planner.client.patch(url, json={"completed": False, "title": "Send report"})
    assert [(b["status"], b["title"]) for b in planner.blocks()] == [("scheduled", "Send report")]


def test_deleting_a_task_removes_its_block_and_restoring_brings_it_back(planner):
    task_id = planner.add_task()
    first = planner.plan()[0]["block_id"]
    planner.client.delete(f"/api/v1/scheduler/blocks/{first}")
    second = planner.plan()[0]["block_id"]
    planner.client.delete(f"/api/v1/todos/{task_id}")
    assert planner.blocks() == []
    assert planner.client.post(f"/api/v1/todos/{task_id}/restore").status_code == 200
    assert [b["id"] for b in planner.blocks()] == [second], "the block the user had removed stays removed"


def test_planning_a_task_again_replaces_its_block(planner):
    task_id = planner.add_task()
    planner.plan(todo_ids=[task_id])
    planner.plan(todo_ids=[task_id])
    assert len(planner.blocks()) == 1


def test_a_task_pinned_to_a_time_is_not_moved(planner):
    task_id = planner.add_task()
    block_id = planner.plan()[0]["block_id"]
    planner.client.patch(f"/api/v1/scheduler/blocks/{block_id}", json={"locked": True})
    assert planner.plan(todo_ids=[task_id]) == []
    assert [b["id"] for b in planner.blocks()] == [block_id]


def test_old_open_tasks_are_planned_behind_many_newer_ones(planner, db):
    from app.db import get_db_client
    from app.repositories import todos
    from app.schemas.todo import TodoCreate

    task_id = planner.add_task("Old but urgent", priority="urgent")
    for index in range(todos.LIST_LIMIT):
        todos.create_todo(get_db_client(), "user-1", TodoCreate(title=f"Done {index}", completed=True))
    assert [slot["todo_id"] for slot in planner.plan(dry_run=True)] == [task_id]
    overview = planner.client.get("/api/v1/scheduler/overview").json()
    assert [todo["id"] for todo in overview["todos"]] == [task_id]


def test_days_that_are_over_are_not_planned(planner):
    planner.add_task()
    now = datetime.now(timezone.utc)
    planned = planner.plan(start_date=(now - timedelta(days=6)).date().isoformat(), days=14)
    assert datetime.fromisoformat(planned[0]["start_at"]) >= now


class TestTimezone:
    PREFERENCES = "/api/v1/scheduler/preferences"

    def test_working_hours_are_in_the_time_zone_of_the_user(self, planner):
        saved = planner.client.put(self.PREFERENCES, json={"timezone": "Asia/Kolkata", "work_start": "09:00"})
        assert saved.json()["timezone"] == "Asia/Kolkata"
        planner.add_task()
        start = datetime.fromisoformat(planner.plan()[0]["start_at"])
        assert start == planner.monday.replace(hour=3, minute=30)  # 09:00 in India

    def test_working_hours_follow_daylight_saving(self):
        from datetime import date

        from app.schemas.scheduler import SchedulerPreferences
        from app.services.scheduler import find_free_slots

        prefs = SchedulerPreferences(timezone="Europe/Berlin", schedule_weekends=True)
        winter, summer = (find_free_slots([], date(2099, month, 10), prefs)[0][0].hour for month in (1, 7))
        assert (winter, summer) == (8, 7)

    def test_repeating_blocks_use_the_weekday_of_the_user(self):
        from zoneinfo import ZoneInfo

        from app.services.scheduler import expand_recurring_blocks

        # Monday 02:00 in India is still Sunday in UTC
        block = {
            "id": "b", "title": "Early class", "recurrence_rule": "WEEKLY:MO",
            "start_at": "2026-11-29T20:30:00+00:00", "end_at": "2026-11-29T21:30:00+00:00",
        }
        window = datetime(2026, 11, 28, tzinfo=timezone.utc), datetime(2026, 12, 8, tzinfo=timezone.utc)
        found = expand_recurring_blocks([block], *window, ZoneInfo("Asia/Kolkata"))
        assert [b["start_at"][:16] for b in found] == ["2026-11-29T20:30", "2026-12-06T20:30"]

    def test_unknown_time_zone_is_rejected_and_unset_is_reported(self, auth_client):
        assert auth_client.get(self.PREFERENCES).json()["timezone"] is None
        assert auth_client.put(self.PREFERENCES, json={"timezone": "Mars/Base"}).status_code == 422

    def test_times_name_their_zone(self, planner):
        """Without it a browser shows them as local time."""
        task_id = planner.add_task()
        planner.plan()
        times = [planner.task(task_id)["scheduled_start"], planner.blocks()[0]["start_at"]]
        times.append(planner.client.get(
            "/api/v1/scheduler/overview", params={"start": planner.monday.isoformat()}
        ).json()["blocks"][0]["start_at"])
        assert all(datetime.fromisoformat(value).tzinfo for value in times), times
