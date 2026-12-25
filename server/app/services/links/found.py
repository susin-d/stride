"""Links nobody has to make, because the records already say that they belong together."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from typing import Any

from app.db import SqlClient
from app.repositories.calls import CallRepository
from app.repositories.record_links import linkable_rows
from app.repositories.whatsapp.chats import list_whatsapp_chats

Row = dict[str, Any]
# The kind of the other record, that record, and why they belong together
Found = tuple[str, Row, str]

_MAX_CALLS = 5
_SEARCHED_CALLS = 200
# Shorter numbers, such as extensions, could be the end of anybody's number
_MIN_SHARED_DIGITS = 9


def _digits(phone: str | None) -> str:
    return "".join(character for character in phone or "" if character.isdigit()).lstrip("0")


def same_phone(first: str | None, second: str | None) -> bool:
    """Whether two numbers are the same, also when one of them lacks its country code."""
    shorter, longer = sorted((_digits(first), _digits(second)), key=len)
    return len(shorter) >= _MIN_SHARED_DIGITS and longer.endswith(shorter)


def _same_text(first: str | None, second: str | None) -> bool:
    return bool(first and first.strip()) and first.strip().casefold() == (second or "").strip().casefold()


def _one(database: SqlClient, user_id: str, kind: str, record_id: str | None, reason: str) -> Iterator[Found]:
    row = linkable_rows(database, user_id, kind).get(record_id) if record_id else None
    if row:
        yield kind, row, reason


def _of_task(database: SqlClient, user_id: str, task: Row) -> Iterator[Found]:
    yield from _one(database, user_id, "milestones", task["milestone_id"], "Milestone of this task")
    blocks = linkable_rows(database, user_id, "calendar_events").list(
        order_by="start_at", descending=False, todo_id=task["id"]
    )
    for block in blocks:
        yield "calendar_events", block, "Time planned for this task"


def _of_milestone(database: SqlClient, user_id: str, milestone: Row) -> Iterator[Found]:
    for task in linkable_rows(database, user_id, "todos").list(milestone_id=milestone["id"]):
        yield "todos", task, "Task of this milestone"


def _of_event(database: SqlClient, user_id: str, event: Row) -> Iterator[Found]:
    yield from _one(database, user_id, "todos", event["todo_id"], "Planned for this task")


def _of_document(database: SqlClient, user_id: str, document: Row) -> Iterator[Found]:
    for job in linkable_rows(database, user_id, "jobs").list(resume_id=document["id"]):
        yield "jobs", job, "Uses it as resume"


def _of_job(database: SqlClient, user_id: str, job: Row) -> Iterator[Found]:
    yield from _one(database, user_id, "documents", job["resume_id"], "Resume used")
    for contact in linkable_rows(database, user_id, "contacts").list():
        if _same_text(contact["company"], job["company"]):
            yield "contacts", contact, "Same company"


def _is_call_with(call: Row, contact: Row, user_id: str) -> bool:
    if call["phone_number"]:
        return same_phone(call["phone_number"], contact["phone"])
    other = call["callee"] if call["caller_id"] == user_id else call["caller"]
    return _same_text(other["email"], contact["email"])


def _of_contact(database: SqlClient, user_id: str, contact: Row) -> Iterator[Found]:
    for job in linkable_rows(database, user_id, "jobs").list():
        if _same_text(job["company"], contact["company"]):
            yield "jobs", job, "Same company"
    if contact["phone"]:
        for chat in list_whatsapp_chats(database, user_id)[0]:
            if not chat.is_group and same_phone(chat.phone_number, contact["phone"]):
                yield "whatsapp_chats", {"id": chat.id, "name": chat.name}, "Same phone number"
    if contact["phone"] or contact["email"]:
        calls = CallRepository(database).list_recent(user_id, _SEARCHED_CALLS)
        for call in [call for call in calls if _is_call_with(call, contact, user_id)][:_MAX_CALLS]:
            yield "calls", call, "Call with this contact"


_FINDERS: dict[str, Callable[[SqlClient, str, Row], Iterator[Found]]] = {
    "todos": _of_task,
    "milestones": _of_milestone,
    "calendar_events": _of_event,
    "documents": _of_document,
    "jobs": _of_job,
    "contacts": _of_contact,
}


def find_links(database: SqlClient, user_id: str, kind: str, row: Row) -> list[Found]:
    return list(_FINDERS[kind](database, user_id, row)) if kind in _FINDERS else []
