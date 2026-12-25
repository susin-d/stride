"""What Eve made for the user, such as documents and presentations."""

from typing import Any

from app.db.sql.table import Table
from app.db.sql.values import iso
from app.models import EveArtifact

_WRITABLE = frozenset({"kind", "title", "version", "content", "previous_versions"})


def summary_to_dict(artifact: EveArtifact) -> dict[str, Any]:
    return {
        "id": artifact.id,
        "kind": artifact.kind,
        "title": artifact.title,
        "version": artifact.version,
        "created_at": iso(artifact.created_at),
        "updated_at": iso(artifact.updated_at),
    }


def artifact_to_dict(artifact: EveArtifact) -> dict[str, Any]:
    return {
        **summary_to_dict(artifact),
        "content": artifact.content,
        "previous_versions": artifact.previous_versions or [],
    }


EVE_ARTIFACTS = Table(EveArtifact, artifact_to_dict, writable=_WRITABLE)
# For lists: leaves out the content, which can be large
EVE_ARTIFACT_SUMMARIES = Table(EveArtifact, summary_to_dict, writable=_WRITABLE)
