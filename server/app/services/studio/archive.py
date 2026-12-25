"""Studio downloads — single responsibility: packing the files of a project into a ZIP."""

import io
import os
import zipfile

from app.repositories import workspace_files as ws_repo

MAX_ARCHIVE_BYTES = 50 * 1024 * 1024
# Installed again with one command, or only useful on the server
_SKIPPED_FOLDERS = frozenset({"node_modules", "__pycache__", "venv"})
_SHARED_ENV_FILE = ".env.example"


class ArchiveTooLargeError(ValueError):
    pass


def _is_skipped(path: str) -> bool:
    *folders, name = path.split("/")
    is_secret = name.startswith(".env") and name != _SHARED_ENV_FILE
    return is_secret or not _SKIPPED_FOLDERS.isdisjoint(folders)


def zip_project(user_id: str, workspace_id: str) -> bytes:
    """All files except dependencies, hidden folders such as .git, and files with secrets."""
    files = [node for node in ws_repo.list_tree(user_id, workspace_id) if not node["is_directory"]]
    files = [node for node in files if not _is_skipped(node["path"])]
    if sum(node["size"] for node in files) > MAX_ARCHIVE_BYTES:
        raise ArchiveTooLargeError("The project is too large to download as one file.")
    root = ws_repo.workspace_root(user_id, workspace_id)
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w", zipfile.ZIP_DEFLATED, strict_timestamps=False) as archive:
        for node in files:
            archive.write(os.path.join(root, node["path"]), node["path"])
    return data.getvalue()
