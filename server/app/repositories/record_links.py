"""Links between workspace records, and the records that can be linked."""

from collections.abc import Iterable
from typing import Any

from sqlalchemy.exc import IntegrityError

from app.core.rls import set_rls_user
from app.db import SqlClient
from app.db.sql import record_links as links_sql
from app.db.sql.contacts import CONTACTS
from app.db.sql.documents import DOCUMENTS
from app.db.sql.hackathons import HACKATHONS
from app.db.sql.jobs import JOBS
from app.db.sql.milestones import MILESTONES
from app.db.sql.payments import PAYMENTS
from app.db.sql.projects import PROJECTS
from app.db.sql.record_links import RECORD_LINKS
from app.db.sql.scheduler import TIMETABLE_BLOCKS
from app.db.sql.todos import TODOS
from app.repositories.user_rows import UserRows

# Each kind of record that can be linked, with the fields a search looks at
_LINKABLE = {
    "todos": (TODOS, ("title",)),
    "projects": (PROJECTS, ("name",)),
    "milestones": (MILESTONES, ("title",)),
    "contacts": (CONTACTS, ("name", "email", "company")),
    "documents": (DOCUMENTS, ("title",)),
    "jobs": (JOBS, ("role", "company")),
    "hackathons": (HACKATHONS, ("title", "organizer")),
    "payments": (PAYMENTS, ("title",)),
    "calendar_events": (TIMETABLE_BLOCKS, ("title",)),
}
LINKABLE_KINDS = tuple(_LINKABLE)


def linkable_rows(database: SqlClient, user_id: str, kind: str) -> UserRows:
    return UserRows(database, _LINKABLE[kind][0], user_id)


def search_linkable(database: SqlClient, user_id: str, kind: str, text: str, limit: int) -> list[dict[str, Any]]:
    """The newest records of a kind that contain the text, or simply the newest ones without a text."""
    return linkable_rows(database, user_id, kind).search(_LINKABLE[kind][1], text, limit)


def list_links(database: SqlClient, user_id: str, kind: str, record_id: str) -> list[dict[str, Any]]:
    """What a record is linked with, as ``link_id``, ``kind`` and ``id`` of the other record."""
    with database.transaction() as session:
        set_rls_user(session, user_id)
        links = links_sql.list_links_of(session, user_id, kind, record_id)
    result = []
    for link in links:
        other = "b" if (link["a_kind"], link["a_id"]) == (kind, record_id) else "a"
        result.append({"link_id": link["id"], "kind": link[f"{other}_kind"], "id": link[f"{other}_id"]})
    return result


def _pair(first: tuple[str, str], second: tuple[str, str]) -> dict[str, str]:
    (a_kind, a_id), (b_kind, b_id) = sorted((first, second))
    return {"a_kind": a_kind, "a_id": a_id, "b_kind": b_kind, "b_id": b_id}


def add_link(database: SqlClient, user_id: str, first: tuple[str, str], second: tuple[str, str]) -> str:
    """Link two records, given as (kind, id); returns the id of the link, also when it existed before."""
    pair = _pair(first, second)
    with database.transaction() as session:
        set_rls_user(session, user_id)
        existing = RECORD_LINKS.list(session, user_id, limit=1, **pair)
        if existing:
            return existing[0].id
        try:
            with session.begin_nested():
                return RECORD_LINKS.insert(session, user_id, pair).id
        except IntegrityError:
            return RECORD_LINKS.list(session, user_id, limit=1, **pair)[0].id


def remove_link(database: SqlClient, user_id: str, link_id: str) -> bool:
    return UserRows(database, RECORD_LINKS, user_id).delete(link_id)


def remove_link_between(
    database: SqlClient, user_id: str, first: tuple[str, str], second: tuple[str, str]
) -> bool:
    links = UserRows(database, RECORD_LINKS, user_id).list(**_pair(first, second))
    return bool(links) and remove_link(database, user_id, links[0]["id"])


def count_project_tasks(
    database: SqlClient, user_id: str, project_ids: Iterable[str]
) -> dict[str, tuple[int, int]]:
    """For each project with linked tasks, how many it has and how many are done."""
    if not (ids := list(project_ids)):
        return {}
    with database.transaction() as session:
        set_rls_user(session, user_id)
        return links_sql.count_project_tasks(session, user_id, ids)
