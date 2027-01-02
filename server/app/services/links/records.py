"""Linking records by hand, and everything a record is linked with."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime

from app.db import SqlClient
from app.repositories import record_links
from app.repositories.record_links import LINKABLE_KINDS, linkable_rows
from app.schemas.record_link import LinkedRecord, RecordRef, RecordSummary
from app.services.links.found import find_links
from app.services.links.summaries import summarize
from app.services.user_time import user_zone
from app.services.workspace_cache import forget_cached_records

_RESULTS_PER_KIND = 5


def _today(database: SqlClient, user_id: str) -> date:
    return datetime.now(user_zone(database, user_id)).date()


def list_linked_records(database: SqlClient, user_id: str, record: RecordRef) -> list[LinkedRecord] | None:
    """Links made by hand first, then those Stride found; None when the user has no such record."""
    with database.batch_transaction(user_id):
        row = linkable_rows(database, user_id, record.kind).get(record.id)
        if row is None:
            return None
        today = _today(database, user_id)
        links = record_links.list_links(database, user_id, record.kind, record.id)
        ids_by_kind = defaultdict(list)
        for link in links:
            ids_by_kind[link["kind"]].append(link["id"])
        rows = {
            (kind, other["id"]): other
            for kind, ids in ids_by_kind.items()
            for other in linkable_rows(database, user_id, kind).get_many(ids)
        }
        linked = {}
        for link in links:
            key = (link["kind"], link["id"])
            # A deleted record is left out; its links are back when it is restored
            if key in rows:
                summary = summarize(link["kind"], rows[key], today)
                linked[key] = LinkedRecord(**summary.model_dump(), link_id=link["link_id"])
        for kind, other, reason in find_links(database, user_id, record.kind, row):
            if (kind, other["id"]) not in linked:
                summary = summarize(kind, other, today)
                linked[kind, other["id"]] = LinkedRecord(**summary.model_dump(), reason=reason)
        return list(linked.values())


def link_records(database: SqlClient, user_id: str, first: RecordRef, second: RecordRef) -> str | None:
    """Returns the id of the link, or None when the user does not have one of the records."""
    if first == second:
        raise ValueError("A record cannot be linked to itself.")
    with database.batch_transaction(user_id):
        if any(linkable_rows(database, user_id, ref.kind).get(ref.id) is None for ref in (first, second)):
            return None
        link_id = record_links.add_link(database, user_id, (first.kind, first.id), (second.kind, second.id))
    forget_cached_records(user_id, "projects")
    return link_id


def unlink(database: SqlClient, user_id: str, link_id: str) -> bool:
    removed = record_links.remove_link(database, user_id, link_id)
    forget_cached_records(user_id, "projects")
    return removed


def unlink_records(database: SqlClient, user_id: str, first: RecordRef, second: RecordRef) -> bool:
    removed = record_links.remove_link_between(
        database, user_id, (first.kind, first.id), (second.kind, second.id)
    )
    forget_cached_records(user_id, "projects")
    return removed


def search_linkable_records(
    database: SqlClient, user_id: str, text: str, kinds: list[str] | None = None
) -> list[RecordSummary]:
    cleaned = text.strip()
    with database.batch_transaction(user_id):
        today = _today(database, user_id)
        return [
            summarize(kind, row, today)
            for kind in kinds or LINKABLE_KINDS
            for row in record_links.search_linkable(database, user_id, kind, cleaned, _RESULTS_PER_KIND)
        ]
