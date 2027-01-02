"""Automatic migrations: legacy databases are upgraded on start, safely and only once.

Runs on SQLite always, and on PostgreSQL when TEST_POSTGRES_URL points at a
disposable database (its ``public`` schema is wiped). CI provides one.
"""

import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import pytest
from sqlalchemy import Boolean, Column, Integer, MetaData, String, Table, create_engine, insert, inspect, select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.schema import CreateTable

import app.models  # noqa: F401  (registers every table)
from app.db.migrations import run_migrations
from app.db.migrations.schema_sync import MigrationError
from app.db.migrations.steps import Step
from app.db.session import Base, _to_sync_url
from app.models import Contact, WhatsAppChat, WhatsAppMessage

POSTGRES_URL = os.getenv("TEST_POSTGRES_URL")


@pytest.fixture(params=["sqlite", "postgres"])
def engine(request, tmp_path):
    if request.param == "sqlite":
        engine = create_engine(f"sqlite:///{tmp_path / 'migrations.sqlite3'}")
    else:
        if not POSTGRES_URL:
            pytest.skip("TEST_POSTGRES_URL is not set")
        engine = create_engine(_to_sync_url(POSTGRES_URL))
        with engine.begin() as conn:
            conn.execute(text("DROP SCHEMA public CASCADE"))
            conn.execute(text("CREATE SCHEMA public"))
    yield engine
    engine.dispose()


def _columns(engine, table):
    return {column["name"] for column in inspect(engine).get_columns(table)}


def _rewind_to_before_kanban(engine):
    """Undo the kanban/milestones release and leave two old tasks behind."""
    with engine.begin() as conn:
        conn.execute(text("DROP TABLE schema_migrations"))
        conn.execute(text("DROP TABLE milestones"))
        conn.execute(text("DROP INDEX ix_todos_user_deleted_due"))
        conn.execute(text("DROP INDEX IF EXISTS ix_todos_user_milestone"))
        conn.execute(text("ALTER TABLE todos DROP COLUMN status"))
        conn.execute(text("ALTER TABLE todos DROP COLUMN milestone_id"))
        conn.execute(text(
            "INSERT INTO users (id, email, combined_accounts, created_at, updated_at)"
            " VALUES ('u', 'u@example.com', '[]', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
        ))
        for task_id, completed in (("open", "FALSE"), ("finished", "TRUE")):
            conn.execute(text(
                "INSERT INTO todos (id, user_id, title, completed, priority, duration_minutes, preferred_window,"
                " energy_level, source, auto_scheduled, locked, deleted, created_at, updated_at)"
                f" VALUES ('{task_id}', 'u', 't', {completed}, 'medium', 30, 'any', 'medium', 'manual',"
                " FALSE, FALSE, FALSE, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
            ))


def test_new_database_is_created_then_left_alone(engine):
    assert "table todos" in run_migrations(engine, Base.metadata)
    assert run_migrations(engine, Base.metadata) == []


def test_old_database_is_upgraded_without_losing_data(engine):
    run_migrations(engine, Base.metadata)
    _rewind_to_before_kanban(engine)

    changes = run_migrations(engine, Base.metadata)

    assert {
        "table milestones",
        "column todos.status",
        "column todos.milestone_id",
        "index ix_todos_user_deleted_due",
    } <= set(changes)
    with engine.connect() as conn:
        assert dict(conn.execute(text("SELECT id, status FROM todos")).all()) == {"open": "todo", "finished": "done"}
    assert run_migrations(engine, Base.metadata) == []


def test_old_contacts_jobs_and_projects_get_the_new_columns(engine):
    added = {
        "contacts": ("category", "avatar_url", "starred"),
        "jobs": ("interview_date", "deadline"),
        "projects": ("github_url", "live_url"),
    }
    run_migrations(engine, Base.metadata)
    with engine.begin() as conn:
        for table, columns in added.items():
            for column in columns:
                conn.execute(text(f"ALTER TABLE {table} DROP COLUMN {column}"))
        conn.execute(text(
            "INSERT INTO users (id, email, combined_accounts, created_at, updated_at)"
            " VALUES ('u', 'u@example.com', '[]', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
        ))
        conn.execute(text(
            "INSERT INTO contacts (id, user_id, name, deleted, created_at, updated_at)"
            " VALUES ('c', 'u', 'Ada', FALSE, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
        ))

    changes = run_migrations(engine, Base.metadata)

    assert set(changes) == {f"column {table}.{column}" for table, columns in added.items() for column in columns}
    with engine.connect() as conn:
        row = conn.execute(select(Contact.name, Contact.category, Contact.avatar_url, Contact.starred)).one()
    assert tuple(row) == ("Ada", "general", None, False)
    assert run_migrations(engine, Base.metadata) == []


def _legacy_things(engine):
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE things (id INTEGER PRIMARY KEY)"))
        conn.execute(text("INSERT INTO things VALUES (1)"))


def test_existing_rows_receive_model_defaults(engine):
    _legacy_things(engine)
    metadata = MetaData()
    Table(
        "things", metadata,
        Column("id", Integer, primary_key=True),
        Column("label", String(20), default="it's", nullable=False),
        Column("active", Boolean, default=True, nullable=False),
        Column("note", String(20)),
    )
    run_migrations(engine, metadata, steps=())
    with engine.connect() as conn:
        assert tuple(conn.execute(text("SELECT label, active, note FROM things")).one()) == ("it's", True, None)


def test_required_column_without_default_is_refused(engine):
    _legacy_things(engine)
    metadata = MetaData()
    Table("things", metadata, Column("id", Integer, primary_key=True), Column("owner", String(20), nullable=False))
    with pytest.raises(MigrationError, match="things.owner"):
        run_migrations(engine, metadata, steps=())


def test_steps_run_once(engine):
    metadata = MetaData()
    Table("things", metadata, Column("id", Integer, primary_key=True))
    steps = (Step("0001_seed", ("INSERT INTO things VALUES (1)",)),)
    assert "step 0001_seed" in run_migrations(engine, metadata, steps)
    assert run_migrations(engine, metadata, steps) == []


class TestPostgresOnly:
    @pytest.fixture(autouse=True)
    def _postgres(self, engine):
        if engine.dialect.name != "postgresql":
            pytest.skip("PostgreSQL behaviour")

    def test_failed_migration_changes_nothing(self, engine):
        _legacy_things(engine)
        metadata = MetaData()
        Table("things", metadata, Column("id", Integer, primary_key=True), Column("note", String(20)))
        with pytest.raises(DBAPIError):
            run_migrations(engine, metadata, (Step("0001_broken", ("UPDATE missing SET x = 1",)),))
        assert _columns(engine, "things") == {"id"}
        assert not inspect(engine).has_table("schema_migrations")

    def test_servers_starting_together_do_not_clash(self, engine):
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda _: run_migrations(engine, Base.metadata), range(4)))
        assert sorted(bool(changes) for changes in results) == [False, False, False, True]

    def test_restricted_role_can_start_when_up_to_date(self, engine):
        run_migrations(engine, Base.metadata)
        with engine.begin() as conn:
            conn.execute(text("DROP ROLE IF EXISTS migration_test_app"))
            conn.execute(text("CREATE ROLE migration_test_app LOGIN PASSWORD 'test'"))
            conn.execute(text("GRANT USAGE ON SCHEMA public TO migration_test_app"))
            conn.execute(text("GRANT SELECT ON ALL TABLES IN SCHEMA public TO migration_test_app"))
        restricted = create_engine(engine.url.set(username="migration_test_app", password="test"))
        try:
            assert run_migrations(restricted, Base.metadata) == []
        finally:
            restricted.dispose()


def _rewind_to_shared_whatsapp_ids(engine):
    """Undo the release that gave every user their own WhatsApp ids, and leave some old rows behind."""
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM schema_migrations WHERE version >= '0003'"))
        for user_id in ("a", "b"):
            conn.execute(text(
                "INSERT INTO users (id, email, combined_accounts, created_at, updated_at)"
                f" VALUES ('{user_id}', '{user_id}@example.com', '[]', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
            ))
        for model, new_columns in ((WhatsAppChat, ["cleared_at"]), (WhatsAppMessage, ["media_data", "deleted"])):
            table = model.__table__
            table.drop(conn)
            definition = str(CreateTable(table).compile(conn)).replace("PRIMARY KEY (user_id, id)", "PRIMARY KEY (id)")
            conn.execute(text(definition))
            conn.execute(insert(table), _old_whatsapp_rows(table.name))
            for column in new_columns:
                conn.execute(text(f"ALTER TABLE {table.name} DROP COLUMN {column}"))


def _old_whatsapp_rows(table):
    if table == "whatsapp_chats":
        synced = datetime(2026, 9, 1, tzinfo=timezone.utc)
        return [{"id": chat_id, "user_id": "a", "name": chat_id, "updated_at": synced} for chat_id in ("eve", "g@g.us")]
    return [_old_message(message_id, "a", day) for message_id, day in (("m1", 1), ("m2", 2))]


def _old_message(message_id, user_id, day):
    timestamp = datetime(2026, 8, day, 10, tzinfo=timezone.utc)
    return {"id": message_id, "user_id": user_id, "chat_id": "g@g.us", "sender_id": "x", "content": "", "timestamp": timestamp}


def test_whatsapp_ids_become_unique_per_user(engine):
    run_migrations(engine, Base.metadata)
    _rewind_to_shared_whatsapp_ids(engine)

    run_migrations(engine, Base.metadata)

    for table in ("whatsapp_chats", "whatsapp_messages"):
        assert inspect(engine).get_pk_constraint(table)["constrained_columns"] == ["user_id", "id"]
    assert "ix_whatsapp_chats_user_order" in {index["name"] for index in inspect(engine).get_indexes("whatsapp_chats")}
    with engine.begin() as conn:
        # The list is ordered by the last message, not by the last sync.
        updated_at = conn.scalar(select(WhatsAppChat.updated_at).where(WhatsAppChat.id == "g@g.us"))
        assert (updated_at.month, updated_at.day) == (8, 2)
        assert conn.scalar(text("SELECT COUNT(*) FROM whatsapp_messages")) == 2
        assert conn.scalar(text("SELECT is_pinned FROM whatsapp_chats WHERE id = 'eve'"))
        conn.execute(insert(WhatsAppMessage.__table__), [_old_message("m1", "b", 1)])
    assert run_migrations(engine, Base.metadata) == []


def test_recurring_schedules_get_the_run_they_name(engine):
    from app.db.migrations.schedule_changes import plan_recurring_schedules
    from app.models import EveSchedule, User, UserSetting

    run_migrations(engine, Base.metadata)
    wrong = datetime(2020, 1, 1, 17, 23, tzinfo=timezone.utc)
    schedules = {"daily": "0 9 * * *", "unreadable": "every day"}
    with engine.begin() as conn:
        conn.execute(insert(User.__table__).values(id="u", email="u@example.com"))
        conn.execute(insert(UserSetting.__table__).values(
            user_id="u", category="scheduler", settings={"timezone": "Asia/Kolkata"}
        ))
        for schedule_id, expression in schedules.items():
            conn.execute(insert(EveSchedule.__table__).values(
                id=schedule_id, user_id="u", schedule_type="recurring", cron_expression=expression, next_run_at=wrong
            ))
        plan_recurring_schedules(conn)
        runs = dict(conn.execute(select(EveSchedule.id, EveSchedule.next_run_at)).tuples().all())
    assert (runs["daily"].hour, runs["daily"].minute) == (3, 30)
    assert runs["unreadable"].year == 2020


def test_time_zone_that_nobody_chose_is_unset(engine):
    from app.db.migrations.settings_changes import unset_default_timezone
    from app.models import User, UserSetting

    run_migrations(engine, Base.metadata)
    saved = {"default": {"timezone": "UTC", "work_start": "08:00"}, "chosen": {"timezone": "Asia/Tokyo"}}
    with engine.begin() as conn:
        for user_id, settings in saved.items():
            conn.execute(insert(User.__table__).values(id=user_id, email=f"{user_id}@example.com"))
            conn.execute(insert(UserSetting.__table__).values(user_id=user_id, category="scheduler", settings=settings))
        unset_default_timezone(conn)
        rows = conn.execute(select(UserSetting.user_id, UserSetting.settings)).tuples().all()
    assert dict(rows) == {"default": {"work_start": "08:00"}, "chosen": {"timezone": "Asia/Tokyo"}}
