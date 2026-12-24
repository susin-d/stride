"""Where workspaces are on disk, and keeping every path inside its workspace."""

import os
import re
import uuid

from app.core.config import settings

REGISTRY_FILENAME = ".workspaces.json"
_REGISTRY_PREFIX = ".workspaces"


def user_folder(user_id: str) -> str:
    """The folder that holds all workspaces of a user."""
    return os.path.join(os.path.abspath(settings.workspace_storage_path), user_id)


def sanitize_workspace_id(workspace_id: str) -> str:
    """Sanitize workspace identifier to prevent path traversal."""
    if not workspace_id:
        return "default"
    cleaned = re.sub(r"[^a-zA-Z0-9_-]", "-", workspace_id.strip()).strip("-")
    return cleaned or "default"


def workspace_root(user_id: str, workspace_id: str = "default") -> str:
    """Return the absolute disk path for a specific user workspace."""
    return os.path.join(user_folder(user_id), sanitize_workspace_id(workspace_id))


def is_registry_file(filename: str) -> bool:
    return filename.startswith(_REGISTRY_PREFIX)


def is_inside(root: str, path: str) -> bool:
    """Whether the path is in the folder after following all symbolic links."""
    real_root, real_path = os.path.realpath(root), os.path.realpath(path)
    return real_path == real_root or real_path.startswith(real_root + os.sep)


def safe_path(user_id: str, relative_path: str, workspace_id: str = "default") -> str:
    """Resolve a relative path inside the user workspace, rejecting traversal and symlinks."""
    parts = relative_path.replace("\\", "/").split("/")
    if "\x00" in relative_path or relative_path.startswith(("/", "\\")) or ".." in parts:
        raise ValueError("Path traversal is not allowed.")
    root = workspace_root(user_id, workspace_id)
    path = os.path.abspath(os.path.join(root, relative_path))
    if not is_inside(root, path):
        raise ValueError("Path traversal is not allowed.")
    # Git runs programs that are named in its own folder, so that folder is not for editing
    real_parts = os.path.relpath(os.path.realpath(path), os.path.realpath(root)).split(os.sep)
    if is_registry_file(real_parts[-1]) or any(part.lower() == ".git" for part in [*parts, *real_parts]):
        raise ValueError("Access denied.")
    return path


def replace_file(path: str, data: bytes) -> None:
    """Write a file in one step: readers see the old or the new content, also after a crash."""
    unfinished = f"{path}.{uuid.uuid4().hex}.tmp"
    try:
        with open(unfinished, "wb") as file:
            file.write(data)
        os.replace(unfinished, path)
    finally:
        if os.path.exists(unfinished):
            os.remove(unfinished)
