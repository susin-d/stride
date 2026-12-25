"""Artifact downloads — single responsibility: which file formats there are, and making them."""

from typing import Any, NamedTuple

from app.services.artifacts.docx_export import export_docx
from app.services.artifacts.pptx_export import export_pptx
from app.services.artifacts.store import ArtifactError

_WORD = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
_POWERPOINT = "application/vnd.openxmlformats-officedocument.presentationml.presentation"


class ExportedFile(NamedTuple):
    data: bytes
    media_type: str


_EXPORTS = {
    ("document", "docx"): lambda a: ExportedFile(export_docx(a["title"], a["content"]["markdown"]), _WORD),
    ("document", "md"): lambda a: ExportedFile(a["content"]["markdown"].encode(), "text/markdown; charset=utf-8"),
    ("presentation", "pptx"): lambda a: ExportedFile(export_pptx(a["title"], a["content"]), _POWERPOINT),
}


def export_artifact(artifact: dict[str, Any], file_format: str) -> ExportedFile:
    export = _EXPORTS.get((artifact["kind"], file_format))
    if export is None:
        raise ArtifactError(f"A {artifact['kind']} cannot be downloaded as {file_format}.")
    return export(artifact)
