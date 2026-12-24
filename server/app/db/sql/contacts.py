"""Contacts."""

from __future__ import annotations

from typing import Any

from app.db.sql.table import Table
from app.models import Contact


def contact_to_dict(c: Contact) -> dict[str, Any]:
    """Serialize Contact model as a dictionary."""
    return {
        "id": c.id,
        "name": c.name,
        "email": c.email,
        "phone": c.phone,
        "company": c.company,
        "role": c.role,
        "category": c.category,
        "notes": c.notes,
        "avatar_url": c.avatar_url,
        "starred": c.starred,
        "deleted": c.deleted,
        "deleted_at": c.deleted_at.isoformat() if c.deleted_at else None,
        "created_at": c.created_at.isoformat() if c.created_at else "",
        "updated_at": c.updated_at.isoformat() if c.updated_at else "",
    }


CONTACTS = Table(
    Contact,
    contact_to_dict,
    writable=frozenset(
        {
            "name", "email", "phone", "company", "role", "category", "notes", "avatar_url", "starred",
        }
    ),
)
