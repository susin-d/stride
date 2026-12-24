"""Service tests: times that an AI model reads in text or writes in a tool call are the user's local time."""

import json
from datetime import datetime
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest

from app.db import get_db_client
from app.repositories import timetable as timetable_repo
from app.repositories.eve_schedules import EveScheduleRepository
from app.repositories.hackathons import HackathonRepository
from app.schemas.scheduler import SchedulerPreferences
from app.services import user_time
from app.services.eve import chat_context
from app.services.eve.dispatcher import dispatch_tool
from app.services.intake import extractor, ingest_candidates
from app.services.whatsapp import auto_schedule

USER = "user-1"
KOLKATA = ZoneInfo("Asia/Kolkata")
CONFIG = SimpleNamespace(provider="openai", model="gpt-test", client_options={})


class _Model:
    """Answers with fixed items and keeps the instructions it was given."""

    def __init__(self, *items: dict):
        self._text = json.dumps({"items": items})
        self.instructions = ""

    def normalize_messages(self, messages):
        return messages

    def call(self, *, instructions, **_kwargs):
        self.instructions = instructions
        return SimpleNamespace(text=self._text)


class _NightInUtc(datetime):
    """It is already the 26th in India while UTC is still on the 25th."""

    @classmethod
    def now(cls, tz=None):
        return datetime.fromisoformat("2026-12-25T20:30:00+00:00").astimezone(tz)


@pytest.fixture(autouse=True)
def user_in_india(db, monkeypatch):
    timetable_repo.save_preferences(get_db_client(), USER, SchedulerPreferences(timezone="Asia/Kolkata"))
    monkeypatch.setattr(user_time, "datetime", _NightInUtc)


@pytest.fixture
def answer(monkeypatch):
    def use(module, *items: dict) -> _Model:
        model = _Model(*items)
        monkeypatch.setattr(module, "any_provider_available", lambda: True)
        monkeypatch.setattr(module, "resolve_ai_config", lambda *_args, **_kwargs: CONFIG)
        monkeypatch.setitem(module.PROVIDER_CLIENTS, "openai", lambda _options: model)
        return model

    return use


def _minute(text: str) -> str:
    return text[:16]


@pytest.mark.parametrize("written, expected", [
    ("2099-01-05T10:00:00", "2099-01-05T04:30"),
    ("2099-01-05T10:00:00Z", "2099-01-05T10:00"),
    ("2099-01-05T10:00:00-05:00", "2099-01-05T15:00"),
])
def test_only_times_without_an_offset_are_local(written, expected):
    assert _minute(user_time.to_utc(written, KOLKATA).isoformat()) == expected


class TestIntake:
    def _extract(self):
        return extractor.extract_candidates(
            get_db_client(), USER, source="email", source_label="Mail", text="Meeting tomorrow at 10"
        )

    def test_meeting_is_on_the_timetable_at_the_local_hour(self, answer):
        model = answer(extractor, {
            "proposed_kind": "timetable_block", "title": "Meeting",
            "start_at": "2099-01-05T10:00:00", "end_at": "2099-01-05T11:00:00",
        })
        ingest_candidates(
            get_db_client(), USER, source="email", source_ref_id=None, source_label="Mail", raw_excerpt="",
            candidates=self._extract(), force_auto_apply=True,
        )
        [block] = timetable_repo.list_blocks(get_db_client(), USER)
        assert (_minute(block["start_at"]), _minute(block["end_at"])) == ("2099-01-05T04:30", "2099-01-05T05:30")
        assert "Saturday 2026-12-26 02:00 (time zone Asia/Kolkata)" in model.instructions

    def test_unreadable_time_does_not_lose_the_item(self, answer):
        answer(extractor, {"proposed_kind": "todo", "title": "Call", "start_at": "tomorrow-ish"})
        [item] = self._extract()
        assert (item["title"], item["start_at"]) == ("Call", None)


class TestWhatsApp:
    def _read(self):
        return auto_schedule._extract_and_schedule_sync(
            get_db_client(), USER, "1555@s.whatsapp.net", "Alice", "Alice", "Remind me at 9 on Monday", False, False
        )

    def test_reminder_and_hackathon_are_at_the_local_hour(self, answer):
        model = answer(
            auto_schedule,
            {"kind": "eve_schedule", "title": "Ping", "prompt": "Ping", "execute_at": "2099-01-05T09:00:00"},
            {"kind": "hackathon", "title": "Hack", "starts_at": "2099-01-05T10:00:00", "ends_at": "2099-01-06T10:00:00"},
        )
        self._read()
        [schedule] = EveScheduleRepository(get_db_client(), USER).list()
        [hackathon] = HackathonRepository(get_db_client(), USER).list()
        assert _minute(schedule["next_run_at"]) == "2099-01-05T03:30"
        assert _minute(hackathon["starts_at"]) == "2099-01-05T04:30"
        assert "2026-12-26 02:00" in model.instructions

    def test_reminder_with_an_unreadable_time_does_not_run_now(self, answer):
        answer(auto_schedule, {"kind": "eve_schedule", "title": "Ping", "prompt": "Ping", "execute_at": "Monday 9"})
        self._read()
        assert EveScheduleRepository(get_db_client(), USER).list() == []


class TestEve:
    def test_knows_the_local_time(self, monkeypatch):
        monkeypatch.setattr(chat_context, "resolve_ai_config", lambda *_args, **_kwargs: CONFIG)
        monkeypatch.setitem(chat_context.PROVIDER_CLIENTS, "openai", lambda _options: None)
        context = chat_context.resolve_chat_context(get_db_client(), USER, [{"role": "user", "content": "Hi"}])
        assert "Saturday 2026-12-26 02:00 (time zone Asia/Kolkata)" in context.instructions

    def test_reminder_runs_at_the_local_hour(self):
        arguments = {"title": "Ping", "prompt": "Ping me", "execute_at": "2099-01-05T09:00"}
        result, _, _ = dispatch_tool(get_db_client(), USER, "create_eve_schedule", arguments)
        assert _minute(result["schedule"]["next_run_at"]) == "2099-01-05T03:30"

    def test_is_told_when_a_time_is_unreadable(self):
        arguments = {"title": "Ping", "prompt": "Ping me", "execute_at": "Monday 9"}
        with pytest.raises(ValueError, match="ISO 8601"):  # the tool loop passes it on to her
            dispatch_tool(get_db_client(), USER, "create_eve_schedule", arguments)
        assert EveScheduleRepository(get_db_client(), USER).list() == []

    def test_hackathon_is_added_and_moved_in_local_time(self):
        data = {"title": "Hack", "starts_at": "2099-01-05T10:00:00", "ends_at": "2099-01-06T10:00:00"}
        created, _, _ = dispatch_tool(
            get_db_client(), USER, "create_workspace_record", {"resource": "hackathons", "data": data}
        )
        assert _minute(created["record"]["starts_at"]) == "2099-01-05T04:30"
        moved, _, _ = dispatch_tool(get_db_client(), USER, "update_workspace_record", {
            "resource": "hackathons", "record_id": created["record"]["id"], "changes": {"starts_at": "2099-01-05T12:00:00"},
        })
        assert _minute(moved["record"]["starts_at"]) == "2099-01-05T06:30"
