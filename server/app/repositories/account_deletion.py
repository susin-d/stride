"""Account deletion: removal of a user and everything stored for them."""

from sqlalchemy import delete

from app.core.rls import set_rls_user
from app.db import Base, SqlClient
from app.models import User


def _tables_owned_by_users():
    """Tables whose ``user_id`` refers to a user, children first."""
    for table in reversed(Base.metadata.sorted_tables):
        column = table.columns.get("user_id")
        if column is not None and any(key.column.table.name == User.__tablename__ for key in column.foreign_keys):
            yield table, column


def delete_user_account(database: SqlClient, uid: str) -> bool:
    with database.transaction() as session:
        if session.get(User, uid) is None:
            return False
        set_rls_user(session, uid)
        for table, user_id in _tables_owned_by_users():
            session.execute(delete(table).where(user_id == uid))
        session.execute(delete(User).where(User.id == uid))
        return True
