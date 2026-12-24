"""One-time data changes, applied in order and recorded in ``schema_migrations``.

Columns, tables and indexes need no entry here: change the model instead.
Append new steps at the end and never edit or renumber one that has shipped.
Statements must work on both PostgreSQL and SQLite. A change that needs different
SQL on each goes in ``action``, which runs before the statements.
"""

from typing import Callable, NamedTuple

from sqlalchemy import Connection

from app.db.migrations.primary_keys import scope_whatsapp_keys_to_user
from app.db.migrations.schedule_changes import plan_recurring_schedules
from app.db.migrations.settings_changes import unset_default_timezone


class Step(NamedTuple):
    version: str
    statements: tuple[str, ...] = ()
    action: Callable[[Connection], None] | None = None


STEPS: tuple[Step, ...] = (
    Step("0001_calls_default_provider", ("UPDATE calls SET provider = 'in_app' WHERE provider IS NULL",)),
    # Tasks finished before the kanban board existed belong in its Done column.
    Step("0002_todos_status_from_completed", ("UPDATE todos SET status = 'done' WHERE completed AND status <> 'done'",)),
    Step("0003_whatsapp_keys_per_user", action=scope_whatsapp_keys_to_user),
    # updated_at used to be bumped by every sync. The chat list needs the time of the last message,
    # with contacts that have none at the end, and Eve's own chat pinned on top.
    Step("0004_whatsapp_chat_order", (
        "UPDATE whatsapp_chats SET updated_at = COALESCE((SELECT MAX(m.timestamp) FROM whatsapp_messages m"
        " WHERE m.user_id = whatsapp_chats.user_id AND m.chat_id = whatsapp_chats.id), '1970-01-01 00:00:00')",
        "UPDATE whatsapp_chats SET is_pinned = TRUE WHERE id = 'eve'",
    )),
    Step("0005_unset_default_timezone", action=unset_default_timezone),
    Step("0006_plan_recurring_schedules", action=plan_recurring_schedules),
)
