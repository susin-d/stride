"""Contacts."""

from app.db import SqlClient
from app.db.sql.contacts import CONTACTS
from app.repositories.user_rows import UserRows
from app.schemas.contact import ContactCreate, ContactResponse, ContactUpdate

LIST_LIMIT = 100


def _rows(database: SqlClient, user_id: str) -> UserRows:
    return UserRows(database, CONTACTS, user_id)


def list_contacts(database: SqlClient, user_id: str, limit: int | None = LIST_LIMIT) -> list[ContactResponse]:
    """Contacts by name; ``limit=None`` returns all of them."""
    rows = _rows(database, user_id).list(order_by="name", descending=False, limit=limit)
    return [ContactResponse(**row) for row in rows]


def list_contacts_page(database: SqlClient, user_id: str, cursor: str | None, limit: int):
    """Pages run from new to old, which stays stable while contacts are added; each page is sorted by name."""
    rows, next_cursor, has_more = _rows(database, user_id).page(cursor, limit)
    contacts = [ContactResponse(**row) for row in rows]
    return sorted(contacts, key=lambda contact: contact.name.lower()), next_cursor, has_more


def get_contact(database: SqlClient, user_id: str, contact_id: str) -> ContactResponse | None:
    row = _rows(database, user_id).get(contact_id)
    return ContactResponse(**row) if row else None


def create_contact(database: SqlClient, user_id: str, contact: ContactCreate) -> ContactResponse:
    return ContactResponse(**_rows(database, user_id).create(contact.model_dump()))


def update_contact(
    database: SqlClient, user_id: str, contact_id: str, changes: ContactUpdate
) -> ContactResponse | None:
    row = _rows(database, user_id).update(contact_id, changes.model_dump(exclude_unset=True))
    return ContactResponse(**row) if row else None


def delete_contact(database: SqlClient, user_id: str, contact_id: str) -> bool:
    return _rows(database, user_id).soft_delete(contact_id)


def restore_contact(database: SqlClient, user_id: str, contact_id: str) -> bool:
    return _rows(database, user_id).restore(contact_id)


def restore_and_get_contact(database: SqlClient, user_id: str, contact_id: str) -> ContactResponse | None:
    row = _rows(database, user_id).restore_and_get(contact_id)
    return ContactResponse(**row) if row else None
