"""Studio publications repository — single responsibility: DB persistence for published subdomains."""

from typing import Any

from app.core.rls import set_rls_user
from app.db import SqlClient
from app.db.sql import studio_publications as pub_sql


def get_by_slug(database: SqlClient, slug: str) -> dict[str, Any] | None:
    """Resolve a public subdomain slug to its publication row (no user RLS filter)."""
    with database.transaction() as session:
        return pub_sql.get_by_slug(session, slug)


def get_by_workspace(database: SqlClient, user_id: str, workspace_id: str) -> dict[str, Any] | None:
    with database.transaction() as session:
        set_rls_user(session, user_id)
        return pub_sql.get_by_workspace(session, user_id, workspace_id)


def list_by_user(database: SqlClient, user_id: str) -> list[dict[str, Any]]:
    with database.transaction() as session:
        set_rls_user(session, user_id)
        return pub_sql.list_by_user(session, user_id)


def upsert_publication(
    database: SqlClient,
    user_id: str,
    workspace_id: str,
    slug: str,
    title: str,
) -> dict[str, Any]:
    with database.transaction() as session:
        set_rls_user(session, user_id)
        return pub_sql.upsert_publication(session, user_id, workspace_id, slug, title)


def delete_by_workspace(database: SqlClient, user_id: str, workspace_id: str) -> bool:
    with database.transaction() as session:
        set_rls_user(session, user_id)
        return pub_sql.delete_by_workspace(session, user_id, workspace_id)
