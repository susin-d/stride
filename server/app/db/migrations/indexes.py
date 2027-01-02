"""Creates indexes missing from the database."""

from __future__ import annotations

import logging

from sqlalchemy import Connection, MetaData, inspect, text
from sqlalchemy.exc import DBAPIError

logger = logging.getLogger(__name__)

# Sorted or partial indexes tuned for specific queries, on top of those declared on the models.
_QUERY_INDEXES = {
    "ix_users_email_normalized": "users(lower(trim(email)))",
    "ix_jobs_user_deleted_created": "jobs(user_id, deleted, created_at DESC, id DESC)",
    "ix_projects_user_deleted_created": "projects(user_id, deleted, created_at DESC, id DESC)",
    "ix_hackathons_user_deleted_created": "hackathons(user_id, deleted, created_at DESC, id DESC)",
    "ix_documents_user_deleted_updated": "documents(user_id, deleted, updated_at DESC, id DESC)",
    "ix_todos_user_deleted_due": "todos(user_id, deleted, due_date, created_at DESC)",
    "ix_todos_user_deleted_sched": "todos(user_id, deleted, scheduled_start)",
    "ix_todos_user_deleted_created": "todos(user_id, deleted, created_at DESC, id DESC)",
    "ix_todos_user_deleted_completed": "todos(user_id, deleted, completed, created_at DESC, id DESC)",
    "ix_todos_user_milestone": "todos(user_id, milestone_id) WHERE deleted = false",
    "ix_milestones_user_deleted_created": "milestones(user_id, deleted, created_at DESC, id DESC)",
    "ix_payments_user_deleted_created": "payments(user_id, deleted, created_at DESC, id DESC)",
    "ix_watchlist_items_user_deleted_created": "watchlist_items(user_id, deleted, created_at DESC, id DESC)",
    "ix_record_links_user_b": "record_links(user_id, b_kind, b_id)",
    "ix_payments_remind_on": "payments(remind_on) WHERE deleted = false",
    "ix_timetable_blocks_user_deleted_start": "timetable_blocks(user_id, deleted, start_at, end_at)",
    "ix_timetable_blocks_user_todo": "timetable_blocks(user_id, todo_id) WHERE deleted = false",
    "ix_scheduler_intake_user_status_created": "scheduler_intake_items(user_id, status, deleted, created_at DESC)",
    "ix_scheduler_intake_user_deleted_created": "scheduler_intake_items(user_id, deleted, created_at DESC)",
    "ix_scheduler_sources_user_deleted": "scheduler_sources(user_id, deleted, created_at DESC)",
    "ix_contacts_user_deleted_name": "contacts(user_id, deleted, name)",
    "ix_contacts_user_deleted_created": "contacts(user_id, deleted, created_at DESC, id DESC)",
    "ix_notifications_user_read_created": "notifications(user_id, read, created_at DESC)",
    "ix_notifications_user_deleted_created": "notifications(user_id, deleted, created_at DESC, id DESC)",
    "ix_calls_status_updated": "calls(status, updated_at) WHERE status='ringing'",
    "ix_calls_receiver_status_updated": "calls(receiver_id, status, updated_at DESC, id DESC)",
    "ix_calls_caller_updated": "calls(caller_id, updated_at DESC, id DESC)",
    "ix_calls_receiver_updated": "calls(receiver_id, updated_at DESC, id DESC)",
    "ix_whatsapp_messages_user_chat_ts": "whatsapp_messages(user_id, chat_id, timestamp DESC)",
    "ix_whatsapp_messages_user_chat_del_ts": "whatsapp_messages(user_id, chat_id, deleted, timestamp DESC, id DESC)",
    "ix_whatsapp_chats_user_order": "whatsapp_chats(user_id, is_pinned DESC, updated_at DESC, id DESC)",
    "ix_whatsapp_approvals_user_created": "whatsapp_approvals(user_id, created_at DESC)",
    "ix_call_approvals_user_created": "call_approvals(user_id, created_at DESC)",
    "ix_eve_artifacts_user_updated": "eve_artifacts(user_id, updated_at DESC, id DESC) WHERE deleted=false",
    "ix_eve_sessions_user_pinned_updated": "eve_sessions(user_id, pinned, updated_at DESC, id DESC)",
    "ix_eve_memories_user_created": "eve_memories(user_id, created_at DESC, id DESC)",
    "ix_eve_schedules_user_created": "eve_schedules(user_id, created_at DESC, id DESC)",
    "ix_eve_skills_user_deleted": "eve_skills(user_id, deleted)",
    "ix_eve_schedules_due": "eve_schedules(next_run_at) WHERE enabled",
    "ix_calls_participants_created": "calls(caller_id, receiver_id, created_at DESC)",
    "ix_user_sessions_user_created": "user_sessions(user_id, created_at DESC, id DESC)",
    "ix_user_sessions_user_last_seen": "user_sessions(user_id, last_seen_at DESC)",
    "ix_user_sessions_jti": "user_sessions(token_jti)",
    "ix_user_sessions_user_device": "user_sessions(user_id, device_id)",
}

_EMBEDDING_INDEX = "ix_eve_memories_embedding"
# HNSW needs pgvector 0.5+; older servers fall back to ivfflat.
_EMBEDDING_INDEX_DEFINITIONS = (
    "eve_memories USING hnsw (embedding vector_cosine_ops)",
    "eve_memories USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100)",
)


def _create_embedding_index(conn: Connection) -> bool:
    """Speeds up Eve's memory search, which still works without it."""
    for definition in _EMBEDDING_INDEX_DEFINITIONS:
        try:
            with conn.begin_nested():
                conn.execute(text(f"CREATE INDEX {_EMBEDDING_INDEX} ON {definition}"))
            return True
        except DBAPIError as error:
            logger.warning("Could not create %s with %s: %s", _EMBEDDING_INDEX, definition, error.orig)
    return False


def create_missing_indexes(conn: Connection, metadata: MetaData) -> list[str]:
    """Create every missing index; returns their names."""
    existing = {
        index["name"] for indexes in inspect(conn).get_multi_indexes().values() for index in indexes
    }
    if conn.dialect.name == "sqlite":
        # SQLAlchemy leaves out SQLite's indexes on expressions
        existing.update(conn.scalars(text("SELECT name FROM sqlite_master WHERE type = 'index'")))
    created = []
    for name, definition in _QUERY_INDEXES.items():
        table_name = definition.partition("(")[0]
        if name not in existing and table_name in metadata.tables:
            conn.execute(text(f"CREATE INDEX {name} ON {definition}"))
            created.append(name)
    existing.update(created)

    for index in (index for table in metadata.sorted_tables for index in table.indexes):
        if index.name in existing:
            continue
        if index.unique:
            # Existing duplicate rows would make this fail and block the whole migration
            logger.warning("Unique index %s is missing; add it with a migration step.", index.name)
            continue
        index.create(conn)
        created.append(index.name)

    wants_embedding_index = conn.dialect.name == "postgresql" and "eve_memories" in metadata.tables
    if wants_embedding_index and _EMBEDDING_INDEX not in existing and _create_embedding_index(conn):
        created.append(_EMBEDDING_INDEX)
    return created
