"""SQL operations for published Studio sites."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models._shared import utc_now
from app.models.studio_publication import StudioPublication


def publication_to_dict(row: StudioPublication) -> dict[str, Any]:
    return {
        "id": row.id,
        "user_id": row.user_id,
        "workspace_id": row.workspace_id,
        "slug": row.slug,
        "title": row.title or "",
        "published_at": row.published_at.isoformat() if row.published_at else None,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


def get_by_slug(session: Session, slug: str) -> dict[str, Any] | None:
    row = session.scalar(select(StudioPublication).where(StudioPublication.slug == slug))
    return publication_to_dict(row) if row else None


def get_by_workspace(session: Session, user_id: str, workspace_id: str) -> dict[str, Any] | None:
    row = session.scalar(
        select(StudioPublication).where(
            StudioPublication.user_id == user_id,
            StudioPublication.workspace_id == workspace_id,
        )
    )
    return publication_to_dict(row) if row else None


def list_by_user(session: Session, user_id: str) -> list[dict[str, Any]]:
    rows = session.scalars(
        select(StudioPublication)
        .where(StudioPublication.user_id == user_id)
        .order_by(StudioPublication.published_at.desc())
    )
    return [publication_to_dict(row) for row in rows]


def upsert_publication(
    session: Session,
    user_id: str,
    workspace_id: str,
    slug: str,
    title: str,
) -> dict[str, Any]:
    now = utc_now()
    existing = session.scalar(
        select(StudioPublication).where(
            StudioPublication.user_id == user_id,
            StudioPublication.workspace_id == workspace_id,
        )
    )
    if existing:
        existing.slug = slug
        existing.title = title
        existing.published_at = now
        existing.updated_at = now
        session.flush()
        return publication_to_dict(existing)

    row = StudioPublication(
        user_id=user_id,
        workspace_id=workspace_id,
        slug=slug,
        title=title,
        published_at=now,
        created_at=now,
        updated_at=now,
    )
    session.add(row)
    session.flush()
    return publication_to_dict(row)


def delete_by_workspace(session: Session, user_id: str, workspace_id: str) -> bool:
    row = session.scalar(
        select(StudioPublication).where(
            StudioPublication.user_id == user_id,
            StudioPublication.workspace_id == workspace_id,
        )
    )
    if not row:
        return False
    session.delete(row)
    session.flush()
    return True
