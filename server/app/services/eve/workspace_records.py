"""Workspace record helpers - single responsibility: CRUD for workspace resources."""

import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextvars import copy_context
from typing import Any
from uuid import uuid4

from app.db import SqlClient
from pydantic import ValidationError

from app.repositories import contacts, documents, milestones, todos
from app.repositories.jobs import JobRepository
from app.repositories.notifications import NotificationRepository
from app.repositories.projects import ProjectRepository
from app.repositories.hackathons import HackathonRepository
from app.schemas.contact import ContactCreate, ContactUpdate
from app.schemas.document import DocumentUpsert
from app.schemas.milestone import MilestoneCreate, MilestoneUpdate
from app.schemas.payment import PaymentCreate, PaymentUpdate
from app.schemas.todo import TodoCreate, TodoUpdate
from app.schemas.workspace import HackathonCreate, HackathonUpdate, JobCreate, JobUpdate, NotificationUpdate, ProjectCreate, ProjectUpdate
from app.services import payments
from app.services.eve import calendar_events
from app.services.eve.constants import MAX_RECORDS_PER_READ, SUPPORTED_RESOURCES
from app.services.eve.visibility import visible_resources
from app.services.scheduler import delete_task, restore_task, update_task
from app.services.user_time import user_zone, with_utc_times

logger = logging.getLogger(__name__)

_HACKATHON_TIMES = ("starts_at", "ends_at")

def _list_records(database: SqlClient, user_id: str, resource: str) -> list[dict[str, Any]]:
    """All of them; ``first_records`` cuts what is sent to the model."""
    if resource not in visible_resources():
        raise ValueError("These records are not available in this conversation.")
    if resource == "todos":
        return [todo.model_dump(mode="json") for todo in todos.list_todos(database, user_id, limit=None)]
    if resource == "projects":
        return ProjectRepository(database, user_id).list()
    if resource == "jobs":
        return JobRepository(database, user_id).list()
    if resource == "hackathons":
        return HackathonRepository(database, user_id).list()
    if resource == "documents":
        return [document.model_dump(mode="json") for document in documents.list_documents(database, user_id, limit=None)]
    if resource == "notifications":
        return NotificationRepository(database, user_id).list()
    if resource == "milestones":
        return [milestone.model_dump(mode="json") for milestone in milestones.list_milestones(database, user_id)]
    if resource == "contacts":
        return [contact.model_dump(mode="json") for contact in contacts.list_contacts(database, user_id, limit=None)]
    if resource == "payments":
        return [payment.model_dump(mode="json") for payment in payments.list_payments(database, user_id)]
    if resource == "calendar_events":
        return calendar_events.list_events(database, user_id)
    raise ValueError("Unsupported workspace resource.")


def first_records(records: list[dict[str, Any]], name: str = "records") -> dict[str, Any]:
    """As many as the model should read at once, and how many there are."""
    result = {name: records[:MAX_RECORDS_PER_READ], "total": len(records)}
    if len(records) > MAX_RECORDS_PER_READ:
        result["note"] = f"Only the first {MAX_RECORDS_PER_READ} are listed. Use search_workspace to find others."
    return result


def open_first(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Finished tasks behind the others, so that a cut list does not hide open ones."""
    return sorted(records, key=lambda record: bool(record.get("completed")))


def _all_records(database: SqlClient, user_id: str) -> dict[str, list[dict[str, Any]]]:
    # P6: Fetch all resource types concurrently instead of serially.
    # The tool loop already runs on a daemon thread, so spawning inner threads
    # here is safe. Reduces total time from ~sum(each read) to ~max(each read).
    results: dict[str, list[dict[str, Any]]] = {}
    with ThreadPoolExecutor(max_workers=len(SUPPORTED_RESOURCES)) as executor:
        futures = {
            # Each in its own copy of the context, which says who is asking
            executor.submit(copy_context().run, _list_records, database, user_id, resource): resource
            for resource in visible_resources()
        }
        for future in as_completed(futures):
            resource = futures[future]
            try:
                results[resource] = future.result()
            except Exception as exc:
                logger.warning("[Workspace Records] Failed to fetch %s for user %s: %s", resource, user_id, exc)
                results[resource] = []
    return results


def _record_text(record: dict[str, Any]) -> str:
    return " ".join(str(value) for value in record.values() if value is not None).lower()




def _clean_record_id(resource: str, record_id: str) -> str:
    if resource == "projects" and record_id.startswith("project-"):
        return record_id.removeprefix("project-")
    return record_id



def _search_records(database: SqlClient, user_id: str, query: str, resources: list[str] | None = None) -> dict[str, Any]:
    terms = [term for term in query.lower().split() if term]
    selected = resources or list(visible_resources())
    results = []
    for resource in selected:
      if resource not in visible_resources():
          continue
      for record in _list_records(database, user_id, resource):
          text = _record_text(record)
          if all(term in text for term in terms):
              results.append({"resource": resource, "record": record})
    return {"query": query, "results": results[:25], "total": len(results)}



def _explain_record(database: SqlClient, user_id: str, resource: str, record_id: str) -> dict[str, Any]:
    record = next((item for item in _list_records(database, user_id, resource) if item["id"] == record_id), None)
    if not record:
        raise ValueError("Record not found.")
    return {"resource": resource, "record": record}



def _create_record(database: SqlClient, user_id: str, resource: str, data: dict[str, Any]) -> dict[str, Any]:
    if resource == "todos":
        return todos.create_todo(database, user_id, TodoCreate.model_validate(data)).model_dump(mode="json")
    if resource == "projects":
        return ProjectRepository(database, user_id).create(ProjectCreate.model_validate(data))
    if resource == "jobs":
        return JobRepository(database, user_id).create(JobCreate.model_validate(data))
    if resource == "hackathons":
        data = with_utc_times(data, _HACKATHON_TIMES, user_zone(database, user_id))
        return HackathonRepository(database, user_id).create(HackathonCreate.model_validate(data))
    if resource == "documents":
        document_id = str(data.pop("id", "") or uuid4())
        return documents.upsert_document(
            database, user_id, document_id, DocumentUpsert.model_validate(data)
        ).model_dump(mode="json")
    if resource == "calendar_events":
        return calendar_events.create_event(database, user_id, data)
    if resource == "milestones":
        created = milestones.create_milestone(database, user_id, MilestoneCreate.model_validate(data))
        return created.model_dump(mode="json")
    if resource == "contacts":
        return contacts.create_contact(database, user_id, ContactCreate.model_validate(data)).model_dump(mode="json")
    if resource == "payments":
        return payments.create_payment(database, user_id, PaymentCreate.model_validate(data)).model_dump(mode="json")
    raise ValueError("Unsupported workspace resource.")



def _update_record(
    database: SqlClient, user_id: str, resource: str, record_id: str, changes: dict[str, Any]
) -> dict[str, Any]:
    record_id = _clean_record_id(resource, record_id)
    if resource == "todos":
        result = update_task(database, user_id, record_id, TodoUpdate.model_validate(changes))
    elif resource == "projects":
        result = ProjectRepository(database, user_id).patch(
            record_id, ProjectUpdate.model_validate(changes).model_dump(exclude_unset=True)
        )
    elif resource == "jobs":
        result = JobRepository(database, user_id).update(
            record_id, JobUpdate.model_validate(changes).model_dump(exclude_unset=True)
        )
    elif resource == "hackathons":
        changes = with_utc_times(changes, _HACKATHON_TIMES, user_zone(database, user_id))
        result = HackathonRepository(database, user_id).update(record_id, HackathonUpdate.model_validate(changes))
    elif resource == "documents":
        existing = next((item for item in _list_records(database, user_id, resource) if item["id"] == record_id), None)
        if not existing:
            result = None
        else:
            merged = {**existing, **changes}
            merged.pop("id", None)
            result = documents.upsert_document(
                database, user_id, record_id, DocumentUpsert.model_validate(merged)
            )
    elif resource == "notifications":
        result = NotificationRepository(database, user_id).update(
            record_id,
            NotificationUpdate.model_validate(changes),
        )
    elif resource == "calendar_events":
        result = calendar_events.update_event(database, user_id, record_id, changes)
    elif resource == "milestones":
        result = milestones.update_milestone(database, user_id, record_id, MilestoneUpdate.model_validate(changes))
    elif resource == "contacts":
        result = contacts.update_contact(database, user_id, record_id, ContactUpdate.model_validate(changes))
    elif resource == "payments":
        result = payments.update_payment(database, user_id, record_id, PaymentUpdate.model_validate(changes))
    else:
        raise ValueError("Unsupported workspace resource.")
    if result is None:
        raise ValueError("Record not found.")
    return result.model_dump(mode="json") if hasattr(result, "model_dump") else result



def _generate_text_artifact(
    database: SqlClient,
    user_id: str,
    kind: str,
    resource: str | None = None,
    record_id: str | None = None,
    prompt: str | None = None,
) -> dict[str, Any]:
    context = None
    if resource and record_id:
        context = _explain_record(database, user_id, resource, record_id)
    return {
        "kind": kind,
        "prompt": prompt or "",
        "context": context,
        "instruction": "Use this context to draft useful text. Do not send external messages.",
    }



def _bulk_update_records(database: SqlClient, user_id: str, resource: str, updates: list[dict[str, Any]]) -> dict[str, Any]:
    updated = []
    errors = []
    for item in updates:
        try:
            updated.append(_update_record(database, user_id, resource, item["record_id"], item["changes"]))
        except (KeyError, TypeError, ValueError, ValidationError) as error:
            errors.append({"record_id": item.get("record_id"), "error": str(error)})
    return {"updated": updated, "errors": errors}



def delete_workspace_record(database: SqlClient, user: dict, resource: str, record_id: str) -> tuple[str, list[str]]:
    user_id = user["uid"]
    record_id = _clean_record_id(resource, record_id)
    if resource == "todos":
        deleted = delete_task(database, user_id, record_id)
    elif resource == "projects":
        deleted = ProjectRepository(database, user_id).delete(record_id)
    elif resource == "jobs":
        deleted = JobRepository(database, user_id).delete(record_id)
    elif resource == "hackathons":
        deleted = HackathonRepository(database, user_id).delete(record_id)
    elif resource == "documents":
        deleted = documents.delete_document(database, user_id, record_id)
    elif resource == "notifications":
        deleted = NotificationRepository(database, user_id).delete(record_id)
    elif resource == "calendar_events":
        deleted = calendar_events.delete_event(database, user_id, record_id)
    elif resource == "milestones":
        deleted = milestones.delete_milestone(database, user_id, record_id)
    elif resource == "contacts":
        deleted = contacts.delete_contact(database, user_id, record_id)
    elif resource == "payments":
        deleted = payments.delete_payment(database, user_id, record_id)
    else:
        raise ValueError("Unsupported workspace resource.")

    if not deleted:
        raise ValueError("Record not found.")
    return f"Soft deleted {resource} record {record_id}. It can be restored within 7 days.", [resource]



def restore_workspace_record(database: SqlClient, user: dict, resource: str, record_id: str) -> tuple[str, list[str]]:
    user_id = user["uid"]
    record_id = _clean_record_id(resource, record_id)
    if resource == "todos":
        restored = restore_task(database, user_id, record_id)
    elif resource == "projects":
        restored = ProjectRepository(database, user_id).restore(record_id)
    elif resource == "jobs":
        restored = JobRepository(database, user_id).restore(record_id)
    elif resource == "hackathons":
        restored = HackathonRepository(database, user_id).restore(record_id)
    elif resource == "documents":
        restored = documents.restore_document(database, user_id, record_id)
    elif resource == "notifications":
        restored = NotificationRepository(database, user_id).restore(record_id)
    elif resource == "calendar_events":
        restored = calendar_events.restore_event(database, user_id, record_id)
    elif resource == "milestones":
        restored = milestones.restore_milestone(database, user_id, record_id)
    elif resource == "contacts":
        restored = contacts.restore_contact(database, user_id, record_id)
    elif resource == "payments":
        restored = payments.restore_payment(database, user_id, record_id)
    else:
        raise ValueError("Unsupported workspace resource.")

    if not restored:
        raise ValueError("Record not found.")
    return f"Restored {resource} record {record_id}.", [resource]



