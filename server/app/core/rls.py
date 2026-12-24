"""Tells PostgreSQL which user a transaction works for, so row-level security can apply."""

from sqlalchemy import text
from sqlalchemy.orm import Session


def set_rls_user(session: Session, user_id: str | None) -> None:
    """Holds until the end of the transaction. Other databases (tests) have no row-level security."""
    if user_id and session.get_bind().dialect.name == "postgresql":
        session.execute(text("SELECT set_config('app.current_user_id', :uid, true)"), {"uid": user_id})
