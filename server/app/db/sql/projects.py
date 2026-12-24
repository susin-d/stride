"""Projects."""

from __future__ import annotations

from typing import Any

from app.db.sql.table import Table
from app.models import Project


def project_to_dict(p: Project) -> dict[str, Any]:
    """Serialize Project model as a dictionary."""
    return {
        "id": p.id,
        "name": p.name,
        "description": p.description or "",
        "status": p.status,
        "progress": p.progress,
        "members": p.members,
        "technologies": p.technologies or [],
        "github_url": p.github_url or "",
        "live_url": p.live_url or "",
        "lifecycle_phase": p.lifecycle_phase,
        "deleted": p.deleted,
        "deleted_at": p.deleted_at.isoformat() if p.deleted_at else None,
        "created_at": p.created_at.isoformat() if p.created_at else "",
        "updated_at": p.updated_at.isoformat() if p.updated_at else "",
    }


PROJECTS = Table(
    Project,
    project_to_dict,
    writable=frozenset(
        {
            "name", "description", "status", "progress", "members", "technologies", "github_url",
            "live_url", "lifecycle_phase",
        }
    ),
)
