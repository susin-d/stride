"""Documents."""

from __future__ import annotations

from typing import Any

from app.db.sql.table import Table
from app.models import Document


def document_to_dict(d: Document) -> dict[str, Any]:
    """Serialize Document model as a dictionary."""
    return {
        "id": d.id,
        "title": d.title,
        "name": d.title or "Untitled",
        "content": d.content,
        "description": d.content or "",
        "folder": d.folder,
        "category": d.folder or "General",
        "url": d.url or "",
        "doc_type": d.doc_type or "FILE",
        "type": d.doc_type or "FILE",
        "size_label": d.size_label or "Unknown",
        "size": d.size_label or "Unknown",
        "drive_file_id": d.drive_file_id,
        "tags": d.tags or [],
        "deleted": d.deleted,
        "deleted_at": d.deleted_at.isoformat() if d.deleted_at else None,
        "created_at": d.created_at.isoformat() if d.created_at else "",
        "updated_at": d.updated_at.isoformat() if d.updated_at else "",
        "modified_at": d.updated_at.isoformat() if d.updated_at else "",
    }


DOCUMENTS = Table(
    Document,
    document_to_dict,
    writable=frozenset(
        {
            "title", "content", "folder", "tags", "url", "doc_type", "size_label", "drive_file_id",
        }
    ),
    aliases={"name": "title", "description": "content", "category": "folder", "type": "doc_type", "size": "size_label", "modified_at": "updated_at"},
)
