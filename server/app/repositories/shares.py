"""Repository for multi-user sharing of projects, documents, and timetables."""

from __future__ import annotations

import secrets
from typing import Any

from sqlalchemy import delete, or_, select

from app.db import SqlClient
from app.db.sql.documents import document_to_dict
from app.db.sql.projects import project_to_dict
from app.db.sql.values import iso
from app.models import Document, Project, User, WorkspaceShare

SHAREABLE_KINDS = frozenset({"projects", "documents", "timetable"})


def _to_dict(s: WorkspaceShare) -> dict[str, Any]:
    return {
        "id": s.id,
        "owner_id": s.owner_id,
        "resource_kind": s.resource_kind,
        "resource_id": s.resource_id,
        "shared_with_user_id": s.shared_with_user_id,
        "shared_with_email": s.shared_with_email,
        "permission": s.permission,
        "public_token": s.public_token,
        "created_at": iso(s.created_at),
    }


def _verify_owner_resource(session, owner_id: str, kind: str, resource_id: str) -> bool:
    if kind == "timetable":
        return True
    model = Project if kind == "projects" else Document
    row = session.get(model, resource_id)
    return row is not None and row.user_id == owner_id and not row.deleted


def create_share(
    database: SqlClient,
    owner_id: str,
    *,
    resource_kind: str,
    resource_id: str,
    shared_with_email: str | None = None,
    permission: str = "view",
    is_public: bool = False,
) -> dict[str, Any]:
    if resource_kind not in SHAREABLE_KINDS:
        raise ValueError(f"Unsupported share kind: {resource_kind!r}")
    if permission not in ("view", "edit"):
        raise ValueError("Permission must be 'view' or 'edit'.")

    with database.transaction() as session:
        if not _verify_owner_resource(session, owner_id, resource_kind, resource_id):
            raise LookupError("Resource not found.")
        email_clean = shared_with_email.strip().lower() if shared_with_email else None
        target_uid = None
        if email_clean:
            target_user = session.scalar(select(User).where(User.email == email_clean))
            if target_user:
                target_uid = target_user.id

        share = WorkspaceShare(
            owner_id=owner_id,
            resource_kind=resource_kind,
            resource_id=resource_id,
            shared_with_user_id=target_uid,
            shared_with_email=email_clean,
            permission=permission,
            public_token=secrets.token_urlsafe(24) if is_public else None,
        )
        session.add(share)
        session.flush()
        return _to_dict(share)


def list_outgoing(database: SqlClient, owner_id: str) -> list[dict[str, Any]]:
    with database.transaction() as session:
        rows = session.scalars(
            select(WorkspaceShare)
            .where(WorkspaceShare.owner_id == owner_id)
            .order_by(WorkspaceShare.created_at.desc())
        )
        return [_to_dict(r) for r in rows]


def list_incoming(database: SqlClient, user_id: str, user_email: str | None = None) -> list[dict[str, Any]]:
    with database.transaction() as session:
        clauses = [WorkspaceShare.shared_with_user_id == user_id]
        if user_email:
            clauses.append(WorkspaceShare.shared_with_email == user_email.strip().lower())
        rows = list(
            session.scalars(
                select(WorkspaceShare)
                .where(or_(*clauses))
                .order_by(WorkspaceShare.created_at.desc())
            )
        )
        results: list[dict[str, Any]] = []
        for share in rows:
            item = _to_dict(share)
            if share.resource_kind == "projects":
                proj = session.get(Project, share.resource_id)
                if proj and not proj.deleted:
                    item["resource"] = project_to_dict(proj)
            elif share.resource_kind == "documents":
                doc = session.get(Document, share.resource_id)
                if doc and not doc.deleted:
                    item["resource"] = document_to_dict(doc)
            results.append(item)
        return results


def revoke_share(database: SqlClient, owner_id: str, share_id: str) -> bool:
    with database.transaction() as session:
        res = session.execute(
            delete(WorkspaceShare).where(
                WorkspaceShare.owner_id == owner_id, WorkspaceShare.id == share_id
            )
        )
        return (res.rowcount or 0) > 0


def read_public_share(database: SqlClient, token: str) -> dict[str, Any] | None:
    with database.transaction() as session:
        share = session.scalar(select(WorkspaceShare).where(WorkspaceShare.public_token == token))
        if share is None:
            return None
        resource = None
        if share.resource_kind == "projects":
            proj = session.get(Project, share.resource_id)
            if proj and not proj.deleted:
                resource = project_to_dict(proj)
        elif share.resource_kind == "documents":
            doc = session.get(Document, share.resource_id)
            if doc and not doc.deleted:
                resource = document_to_dict(doc)
        if resource is None and share.resource_kind != "timetable":
            return None
        return {
            "resource_kind": share.resource_kind,
            "resource_id": share.resource_id,
            "permission": share.permission,
            "resource": resource,
        }
