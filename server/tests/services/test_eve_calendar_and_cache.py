"""Service tests: Eve's calendar and search tools, and lists that show her changes at once."""

import pytest

from app.db import get_db_client
from app.repositories import timetable as timetable_repo
from app.schemas.scheduler import SchedulerPreferences
from app.services.eve.dispatcher import dispatch_tool
from app.services.whatsapp.auto_schedule import _create_scheduled_item

USER = "user-1"


def _run(tool: str, **arguments):
    result, _, _ = dispatch_tool(get_db_client(), USER, tool, arguments)
    assert "error" not in result, result
    return result


def _use_timezone(name: str) -> None:
    timetable_repo.save_preferences(get_db_client(), USER, SchedulerPreferences(timezone=name))


def _block(event_id: str) -> dict:
    return timetable_repo.get_block(get_db_client(), USER, event_id)


class TestCalendarEvents:
    def test_event_is_on_the_timetable_at_the_time_of_the_user(self, db):
        _use_timezone("Asia/Kolkata")
        event = _run("create_calendar_event", title="Review", date="2099-01-05", time="10:00", notes="Room 2")["record"]
        assert (event["date"], event["time"], event["end_time"], event["notes"]) == ("2099-01-05", "10:00", "11:00", "Room 2")
        assert _block(event["id"])["start_at"].startswith("2099-01-05T04:30")
        assert [e["id"] for e in _run("list_calendar_events")["records"]] == [event["id"]]

    def test_event_without_time_takes_whole_days(self, db):
        event = _run("create_calendar_event", title="Trip", date="2099-01-05", end_date="2099-01-07")["record"]
        assert (event["all_day"], event["time"], event["end_date"]) == (True, None, "2099-01-07")
        moved = _run("update_workspace_record", resource="calendar_events", record_id=event["id"], changes={"date": "2099-02-01"})
        assert (moved["record"]["date"], moved["record"]["end_date"]) == ("2099-02-01", "2099-02-03")

    def test_moving_an_event_keeps_its_length(self, db):
        event = _run("create_calendar_event", title="Review", date="2099-01-05", time="10:00")["record"]
        moved = _run("update_workspace_record", resource="event", record_id=event["id"], changes={"time": "14:00"})["record"]
        assert (moved["date"], moved["time"], moved["end_time"]) == ("2099-01-05", "14:00", "15:00")

    def test_delete_and_restore(self, db):
        event_id = _run("create_calendar_event", title="Review", date="2099-01-05")["record"]["id"]
        _run("delete_calendar_event", event_id=event_id)
        assert _run("list_calendar_events")["records"] == []
        _run("restore_workspace_record", resource="calendar_events", record_id=event_id)
        assert len(_run("list_calendar_events")["records"]) == 1

    def test_bad_dates_are_refused(self, db):
        with pytest.raises(ValueError):
            _run("create_calendar_event", title="x", date="2099-01-05", end_date="2099-01-01")

    def test_day_summary_includes_events(self, db):
        _run("create_calendar_event", title="Review", date="2099-01-05")
        summary = _run("workspace_insight", kind="summarize_calendar_day", date="2099-01-05")
        assert [event["title"] for event in summary["events"]] == ["Review"]


def test_search_without_naming_resources_covers_all(db):
    _run("create_workspace_record", resource="todos", data={"title": "Budget draft"})
    _run("create_calendar_event", title="Budget meeting", date="2099-01-05")
    assert {hit["resource"] for hit in _run("search_workspace", query="budget")["results"]} == {"todos", "calendar_events"}


class TestListsAreFresh:
    @pytest.mark.parametrize("resource, url, data", [
        ("todos", "/api/v1/todos", {"title": "New"}),
        ("jobs", "/api/v1/jobs", {"company": "Acme", "role": "Engineer"}),
        ("projects", "/api/v1/projects", {"name": "New"}),
        ("documents", "/api/v1/documents", {"name": "New", "modified_at": "2026-12-01T00:00:00Z", "url": ""}),
    ])
    def test_after_eve_adds_a_record(self, auth_client, resource, url, data):
        def count():
            body = auth_client.get(url).json()
            return len(body if isinstance(body, list) else body["items"])

        assert count() == 0
        _run("create_workspace_record", resource=resource, data=data)
        assert count() == 1

    def test_after_whatsapp_adds_a_task(self, auth_client):
        assert auth_client.get("/api/v1/todos").json() == []
        assert _create_scheduled_item(get_db_client(), USER, {"kind": "todo", "title": "Call Sam"}, "Sam")
        assert len(auth_client.get("/api/v1/todos").json()) == 1

    def test_after_eve_adds_a_schedule(self, auth_client):
        def schedules():
            return auth_client.get("/api/v1/eve/schedules").text

        before = schedules()
        _run("create_eve_schedule", title="Ping", prompt="Ping me", execute_at="2099-01-01T09:00:00Z")
        assert schedules() != before
