"""Artifacts — single responsibility: creating, changing and restoring them, with their older versions."""

import datetime
from typing import Any

from pydantic import BaseModel, ValidationError

from app.core.cache import cache_invalidate_prefix
from app.db import SqlClient
from app.repositories.eve_artifacts import EveArtifactRepository
from app.schemas.eve_artifact import CodeContent, DocumentContent, PresentationContent

MAX_PREVIOUS_VERSIONS = 10
MAX_TITLE_CHARS = 200
_MAX_REPORTED_PROBLEMS = 5

Artifact = dict[str, Any]

_CONTENT_MODELS: dict[str, type[BaseModel]] = {
    "document": DocumentContent,
    "presentation": PresentationContent,
    "code": CodeContent,
}


class ArtifactError(ValueError):
    """The change is not possible; the message is for the user and for Eve."""


class ArtifactNotFoundError(ArtifactError):
    pass


class ArtifactChangedError(ArtifactError):
    """Somebody else, usually Eve, changed it in the meantime."""


def _describe(error: ValidationError) -> str:
    problems = [
        f"{'.'.join(str(part) for part in problem['loc']) or 'content'}: {problem['msg'].removeprefix('Value error, ')}"
        for problem in error.errors()[:_MAX_REPORTED_PROBLEMS]
    ]
    return "The content does not fit. " + "; ".join(problems)


def _checked_content(kind: str, content: dict[str, Any]) -> dict[str, Any]:
    try:
        return _CONTENT_MODELS[kind].model_validate(content).model_dump(exclude_defaults=True)
    except ValidationError as error:
        raise ArtifactError(_describe(error)) from error


def _checked_title(title: str) -> str:
    title = " ".join(title.split())[:MAX_TITLE_CHARS]
    if not title:
        raise ArtifactError("A title is required.")
    return title


def get_artifact(database: SqlClient, user_id: str, artifact_id: str) -> Artifact:
    artifact = EveArtifactRepository(database, user_id).get(artifact_id)
    if artifact is None:
        raise ArtifactNotFoundError("This document does not exist anymore.")
    return artifact


def list_artifacts(database: SqlClient, user_id: str, cursor: str | None, limit: int):
    return EveArtifactRepository(database, user_id).page_of_summaries(cursor, limit, order_by="updated_at")


def _invalidate_artifacts(user_id: str) -> None:
    cache_invalidate_prefix(f"eve:artifacts:{user_id}")


def create_artifact(database: SqlClient, user_id: str, kind: str, title: str, content: dict[str, Any]) -> Artifact:
    values = {"kind": kind, "title": _checked_title(title), "content": _checked_content(kind, content)}
    created = EveArtifactRepository(database, user_id).create(values)
    _invalidate_artifacts(user_id)
    return created


def _with_previous(artifact: Artifact) -> list[dict[str, Any]]:
    current = {
        "version": artifact["version"],
        "title": artifact["title"],
        "content": artifact["content"],
        "saved_at": artifact["updated_at"] or datetime.datetime.now(datetime.timezone.utc).isoformat(),
    }
    return [current, *artifact["previous_versions"]][:MAX_PREVIOUS_VERSIONS]


def change_artifact(
    database: SqlClient,
    user_id: str,
    artifact: Artifact,
    *,
    title: str | None = None,
    content: dict[str, Any] | None = None,
    base_version: int | None = None,
    only_adds: bool = False,
) -> Artifact:
    """Save a change. What it replaces stays as an older version, unless the change only adds something."""
    if base_version is not None and base_version != artifact["version"]:
        raise ArtifactChangedError("This was changed in the meantime. Open the latest version and try again.")
    changes: dict[str, Any] = {"version": artifact["version"] + 1}
    if title is not None:
        changes["title"] = _checked_title(title)
    if content is not None:
        changes["content"] = _checked_content(artifact["kind"], content)
    if not only_adds:
        changes["previous_versions"] = _with_previous(artifact)
    changed = EveArtifactRepository(database, user_id).update(artifact["id"], changes)
    if changed is None:
        raise ArtifactNotFoundError("This document does not exist anymore.")
    _invalidate_artifacts(user_id)
    return changed


def restore_version(database: SqlClient, user_id: str, artifact_id: str, version: int) -> Artifact:
    """Bring back an older version. The present one becomes an older version itself."""
    with database.batch_transaction(user_id):
        artifact = get_artifact(database, user_id, artifact_id)
        previous = next((entry for entry in artifact["previous_versions"] if entry["version"] == version), None)
        if previous is None:
            raise ArtifactNotFoundError("This version is no longer saved.")
        return change_artifact(database, user_id, artifact, title=previous["title"], content=previous["content"])


def update_artifact(
    database: SqlClient,
    user_id: str,
    artifact_id: str,
    **changes: Any,
) -> Artifact:
    """Load and update an artifact inside one database transaction."""
    with database.batch_transaction(user_id):
        artifact = get_artifact(database, user_id, artifact_id)
        return change_artifact(database, user_id, artifact, **changes)


def delete_artifact(database: SqlClient, user_id: str, artifact_id: str) -> None:
    if not EveArtifactRepository(database, user_id).delete(artifact_id):
        raise ArtifactNotFoundError("This document does not exist anymore.")
    _invalidate_artifacts(user_id)
