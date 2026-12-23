"""Finding the schedules that are due, for all users at once."""

from datetime import datetime, timedelta, timezone

from sqlalchemy import event
from sqlalchemy.orm import Session

from app.db import get_db_client
from app.db.session import sync_engine
from app.models import EveSchedule, User
from app.repositories.eve_schedules import list_all_due_schedules


def test_due_schedules_of_all_users_take_one_query(db):
    now = datetime.now(timezone.utc)
    past, future = now - timedelta(minutes=5), now + timedelta(minutes=5)
    with Session(sync_engine) as session:
        session.add_all(User(id=f"u{i}", email=f"u{i}@example.com") for i in range(5))
        session.flush()
        session.add_all(
            [
                EveSchedule(id="due", user_id="u1", next_run_at=past),
                EveSchedule(id="longest-due", user_id="u4", next_run_at=past - timedelta(hours=1)),
                EveSchedule(id="later", user_id="u1", next_run_at=future),
                EveSchedule(id="disabled", user_id="u2", next_run_at=past, enabled=False),
                EveSchedule(id="never", user_id="u3"),
            ]
        )
        session.commit()

    statements = []
    listener = lambda conn, cursor, statement, *rest: statements.append(statement)  # noqa: E731
    event.listen(sync_engine, "before_cursor_execute", listener)
    try:
        due = list_all_due_schedules(get_db_client())
    finally:
        event.remove(sync_engine, "before_cursor_execute", listener)

    assert [(schedule["id"], schedule["user_id"]) for schedule in due] == [("longest-due", "u4"), ("due", "u1")]
    assert len([statement for statement in statements if statement.startswith("SELECT")]) == 1
