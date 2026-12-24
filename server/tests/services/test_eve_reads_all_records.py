"""Service tests: Eve finds, checks and counts records behind the newest hundred."""

from datetime import date, datetime, timedelta, timezone

import pytest

from app.db import get_db_client
from app.repositories import todos
from app.repositories.projects import ProjectRepository
from app.schemas.scheduler import SchedulerPreferences
from app.repositories import timetable as timetable_repo
from app.schemas.todo import TodoCreate
from app.schemas.workspace import ProjectCreate
from app.services.eve import workspace_insights
from app.services.eve.constants import MAX_RECORDS_PER_READ
from app.services.eve.dispatcher import dispatch_tool

USER = "user-1"
TODAY = date(2026, 12, 26)


class _NightInUtc(datetime):
    """In India it is already the 26th, in UTC still the 25th."""

    @classmethod
    def now(cls, tz=None):
        return datetime(2026, 12, 25, 20, 30, tzinfo=timezone.utc).astimezone(tz)


@pytest.fixture(autouse=True)
def user_in_india(db, monkeypatch):
    timetable_repo.save_preferences(get_db_client(), USER, SchedulerPreferences(timezone="Asia/Kolkata"))
    monkeypatch.setattr(workspace_insights, "datetime", _NightInUtc)


def _run(tool: str, **arguments):
    result, _, _ = dispatch_tool(get_db_client(), USER, tool, arguments)
    return result


def _add(title: str, days: int | None = None, completed: bool = False) -> str:
    due = None if days is None else TODAY + timedelta(days=days)
    return todos.create_todo(get_db_client(), USER, TodoCreate(title=title, due_date=due, completed=completed)).id


def _add_newer_tasks(completed: bool = False) -> None:
    for index in range(MAX_RECORDS_PER_READ + 5):
        _add(f"Newer {index}", completed=completed)


def test_old_task_is_found_explained_and_overdue():
    old = _add("Renew passport", days=-3)
    _add_newer_tasks()
    assert [hit["record"]["id"] for hit in _run("search_workspace", query="passport")["results"]] == [old]
    assert _run("explain_record", resource="todos", record_id=old)["record"]["title"] == "Renew passport"
    assert [task["id"] for task in _run("workspace_insight", kind="find_overdue_tasks")["tasks"]] == [old]


def test_long_list_is_cut_but_tells_the_total():
    _add_newer_tasks()
    listed = _run("list_workspace_records", resource="todos")
    assert (len(listed["records"]), listed["total"]) == (MAX_RECORDS_PER_READ, MAX_RECORDS_PER_READ + 5)
    assert "search_workspace" in listed["note"]
    exported = _run("workspace_insight", kind="export_workspace_summary")["summary"]["todos"]
    assert (len(exported["records"]), exported["total"]) == (MAX_RECORDS_PER_READ, MAX_RECORDS_PER_READ + 5)


def test_finished_tasks_do_not_push_open_ones_out_of_the_list():
    old = _add("Still open")
    _add_newer_tasks(completed=True)
    assert _run("list_workspace_records", resource="todos")["records"][0]["id"] == old


def test_short_list_has_no_note():
    _add("Only one")
    listed = _run("list_workspace_records", resource="todos")
    assert (listed["total"], "note" in listed) == (1, False)


def test_other_records_are_counted_completely():
    for index in range(MAX_RECORDS_PER_READ + 5):
        ProjectRepository(get_db_client(), USER).create(ProjectCreate(name=f"Project {index}"))
    counts = _run("workspace_insight", kind="summarize_dashboard")["counts"]
    assert counts["projects"] == MAX_RECORDS_PER_READ + 5


def test_upcoming_starts_today_and_leaves_out_finished_and_past_tasks():
    for index in range(10):
        _add(f"Missed {index}", days=-1 - index)
    _add("Finished", days=1, completed=True)
    _add("Later", days=2)
    _add("Today", days=0)
    _add("Next year", days=60)
    upcoming = _run("workspace_insight", kind="summarize_dashboard")["upcoming_deadlines"]
    assert [item["title"] for item in upcoming] == ["Today", "Later", "Next year"]
    soon = _run("workspace_insight", kind="summarize_upcoming_deadlines")["deadlines"]
    assert [item["title"] for item in soon] == ["Today", "Later"]
    overdue = _run("workspace_insight", kind="find_overdue_tasks")
    assert overdue["total"] == 10 and overdue["tasks"][0]["title"] == "Missed 9"
