"""Hackathons the user added."""

from __future__ import annotations

from typing import Any

from app.db.sql.table import Table
from app.models import Hackathon


def hackathon_to_dict(h: Hackathon) -> dict[str, Any]:
    """Serialize Hackathon model as a dictionary."""
    return {
        "id": h.id,
        "title": h.title,
        "organizer": h.organizer,
        "location": h.location,
        "dates": h.dates,
        "prize": h.prize,
        "status": h.status,
        "hackathon_url": h.hackathon_url,
        "url": h.hackathon_url or "",
        "source": h.source or "",
        "notes": h.notes,
        "starts_at": h.starts_at.isoformat() if h.starts_at else None,
        "ends_at": h.ends_at.isoformat() if h.ends_at else None,
        "mode": h.mode or "online",
        "team_size": h.team_size or "",
        "tags": h.tags or [],
        "deleted": h.deleted,
        "deleted_at": h.deleted_at.isoformat() if h.deleted_at else None,
        "created_at": h.created_at.isoformat() if h.created_at else "",
        "updated_at": h.updated_at.isoformat() if h.updated_at else "",
    }


HACKATHONS = Table(
    Hackathon,
    hackathon_to_dict,
    writable=frozenset(
        {
            "title", "organizer", "location", "dates", "prize", "status", "hackathon_url", "source",
            "notes", "starts_at", "ends_at", "mode", "team_size", "tags",
        }
    ),
    aliases={"url": "hackathon_url"},
)
