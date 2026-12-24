"""Service tests: syncing a source again adds only what is new and follows what changed."""

from datetime import datetime, timedelta, timezone

import pytest

from app.db import get_db_client
from app.repositories import intake as intake_repo
from app.repositories import sources as sources_repo
from app.repositories import timetable as timetable_repo
from app.schemas.scheduler import TimetableBlockUpdate
from app.schemas.sources import SchedulerSourceCreate
from app.services.connectors import adapters
from app.services.connectors.seen_messages import Message, unread_messages
from app.services.intake import ingest_candidates, ingest_feed_events, parse_ics_events
from tests.support.auth import override_settings

USER = "user-1"


def _event(uid: str, day: str, title: str | None = None, extra: str = "") -> str:
    return (
        f"BEGIN:VEVENT\nUID:{uid}\nSUMMARY:{title or uid}\n{extra}"
        f"DTSTART:209901{day}T100000Z\nDTEND:209901{day}T110000Z\nEND:VEVENT\n"
    )


def _sync(*events: str, auto_apply: bool = True) -> list[dict]:
    parsed = parse_ics_events("BEGIN:VCALENDAR\n" + "".join(events) + "END:VCALENDAR")
    return ingest_feed_events(
        get_db_client(), USER, source_id="feed", source_label="Uni", events=parsed, auto_apply=auto_apply
    )


def _blocks() -> list[tuple[str, str]]:
    return [(b["title"], b["start_at"][:10]) for b in timetable_repo.list_blocks(get_db_client(), USER)]


class TestCalendarFeed:
    def test_unchanged_feed_adds_nothing(self, db):
        assert len(_sync(_event("a", "05"), _event("b", "06"))) == 2
        assert _sync(_event("a", "05"), _event("b", "06")) == []
        assert len(_blocks()) == 2

    def test_new_event_is_added_alone(self, db):
        _sync(_event("a", "05"))
        assert [item["title"] for item in _sync(_event("a", "05"), _event("b", "06"))] == ["b"]

    def test_moved_event_moves_its_block_and_keeps_the_users_title(self, db):
        _sync(_event("a", "05"))
        block = timetable_repo.list_blocks(get_db_client(), USER)[0]
        timetable_repo.update_block(get_db_client(), USER, block["id"], TimetableBlockUpdate(title="Mine"))
        assert len(_sync(_event("a", "09"))) == 1
        assert _blocks() == [("Mine", "2099-01-09")]

    def test_event_read_in_the_wrong_zone_is_corrected(self, db):
        """Blocks from before time zones were read move to the right hour on the next sync."""
        event = _event("a", "05").replace("DTSTART:", "DTSTART;TZID=Asia/Kolkata:").replace("0000Z", "0000")
        parsed = parse_ics_events(event)
        wrong = {**parsed[0], "start_at": "2099-01-05T10:00:00+00:00", "end_at": "2099-01-05T11:00:00+00:00"}
        for events in ([wrong], parsed):
            ingest_feed_events(
                get_db_client(), USER, source_id="feed", source_label="Uni", events=events, auto_apply=True
            )
        blocks = timetable_repo.list_blocks(get_db_client(), USER)
        assert [b["start_at"][:16] for b in blocks] == ["2099-01-05T04:30"]

    def test_waiting_item_is_updated_and_dismissed_one_stays_away(self, db):
        waiting, dismissed = _sync(_event("a", "05"), _event("b", "06"), auto_apply=False)
        intake_repo.update_intake_item(get_db_client(), USER, dismissed["id"], {"status": "dismissed"})
        touched = _sync(_event("a", "07"), _event("b", "08"), auto_apply=False)
        assert [(item["id"], item["start_at"][:10]) for item in touched] == [(waiting["id"], "2099-01-07")]

    def test_changed_date_of_a_repeating_event_is_separate(self, db):
        override = _event("a", "12", extra="RECURRENCE-ID:20990111T100000Z\n")
        assert len(_sync(_event("a", "05"), override)) == 2
        assert _sync(_event("a", "05"), override) == []

    def test_items_saved_before_the_fix_are_recognised(self, db):
        events = parse_ics_events("BEGIN:VCALENDAR\n" + _event("a", "05") + _event("b", "06") + "END:VCALENDAR")
        for event in events:
            del event["recurrence_id"]
        ingest_candidates(
            get_db_client(), USER, source="ics_feed", source_ref_id="ics:feed:2", source_label="Uni",
            raw_excerpt="", candidates=events, force_auto_apply=True,
        )
        assert _sync(_event("a", "05"), _event("b", "06")) == []


def test_mail_with_two_tasks_is_read_once(db):
    def scan(reference):
        return ingest_candidates(
            get_db_client(), USER, source="gmail", source_ref_id=reference, source_label="", raw_excerpt="",
            candidates=[{"title": "a"}, {"title": "b"}], force_auto_apply=False,
        )

    assert (len(scan("mail1")), len(scan("mail1")), len(scan("mail10"))) == (2, 0, 2)
    assert intake_repo.find_by_source_ref(get_db_client(), USER, "gmail", "mail1")


class TestMessages:
    @pytest.fixture(autouse=True)
    def secret(self):
        """Settings of a source are encrypted with it."""
        with override_settings(**{f"google_oauth_{name}": name for name in ("client_id", "client_secret", "state_secret")}):
            yield

    @pytest.fixture()
    def sync(self, db, monkeypatch):
        """Sync a Discord channel with the given messages; returns what was given to the AI."""
        read: list[str] = []

        def extract(*_args, text, **_kwargs):
            read.append(text)
            return [{"title": text}]

        monkeypatch.setattr(adapters, "extract_candidates", extract)
        monkeypatch.setattr(adapters, "any_provider_available", lambda: True)
        created = sources_repo.create_source(
            get_db_client(), USER,
            SchedulerSourceCreate(provider="discord", label="Team", config={"token": "t", "channel_id": "c"}),
        )

        async def run(*ids: str):
            read.clear()
            source = sources_repo.get_source_raw(get_db_client(), USER, created["id"])
            messages = [Message(i, None, f"message {i}") for i in ids]
            await adapters._ingest_unread(get_db_client(), USER, source, messages, reference="c", max_items=5)
            return list(read)

        return run

    async def test_only_new_messages_are_read(self, sync):
        assert await sync("1", "2") == ["message 1\nmessage 2"]
        assert await sync("1", "2") == []
        assert await sync("3", "2") == ["message 3"]
        assert len(intake_repo.list_intake_items(get_db_client(), USER)) == 2

    async def test_messages_are_not_lost_without_an_ai_provider(self, sync, monkeypatch):
        with monkeypatch.context() as patch:
            patch.setattr(adapters, "any_provider_available", lambda: False)
            with pytest.raises(ValueError, match="AI provider"):
                await sync("1")
        assert await sync("1") == ["message 1"]

    def test_first_sync_after_the_update_skips_what_the_last_one_read(self):
        last_sync = datetime(2026, 12, 1, tzinfo=timezone.utc)
        old, new = (Message(n, last_sync + timedelta(hours=h), n) for n, h in (("old", -1), ("new", 1)))
        source = {"config": {}, "last_synced_at": last_sync.isoformat(), "last_error": None}
        assert unread_messages([old, new], source) == [new]
        assert unread_messages([old, new], {**source, "last_error": "failed"}) == [old, new]

    def test_changing_the_settings_of_a_source_keeps_what_was_read(self, db):
        from app.schemas.sources import SchedulerSourceUpdate

        database = get_db_client()
        payload = SchedulerSourceCreate(provider="slack", label="Team", config={"token": "old"})
        source_id = sources_repo.create_source(database, USER, payload)["id"]
        sources_repo.save_seen_ids(database, USER, source_id, ["1"])
        sources_repo.update_source(database, USER, source_id, SchedulerSourceUpdate(config={"token": "new"}))
        assert sources_repo.get_source_raw(database, USER, source_id)["config"] == {"token": "new", "seen_ids": ["1"]}
