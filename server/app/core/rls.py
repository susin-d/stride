"""Tells PostgreSQL which user a transaction works for, so row-level security can apply."""

from sqlalchemy import text
from sqlalchemy.orm import Session


def set_rls_user(session: Session, user_id: str | None) -> None:
    """Holds until the end of the transaction. Other databases (tests) have no row-level security."""
    if not user_id or session.get_bind().dialect.name != "postgresql":
        return
    if session.info.get("rls_user_id") == user_id:
        return
    session.execute(text("SELECT set_config('app.current_user_id', :uid, true)"), {"uid": user_id})
    session.info["rls_user_id"] = user_id
