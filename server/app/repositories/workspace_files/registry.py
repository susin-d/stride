"""The user's list of workspaces, kept in one JSON file next to them."""

import json
import logging
import os
import re
import shutil
import threading
import uuid
from collections import defaultdict
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone

from app.repositories.workspace_files.files import count_files
from app.repositories.workspace_files.paths import (
    REGISTRY_FILENAME,
    replace_file,
    sanitize_workspace_id,
    user_folder,
    workspace_root,
)

logger = logging.getLogger(__name__)

# Requests run in threads: without a lock, two changes at once would lose one of them
_locks: dict[str, threading.RLock] = defaultdict(threading.RLock)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _entry(workspace_id: str, name: str) -> dict:
    now = _now_iso()
    return {"id": workspace_id, "name": name, "created_at": now, "updated_at": now}


def _registry_path(user_id: str) -> str:
    return os.path.join(user_folder(user_id), REGISTRY_FILENAME)


def _save(user_id: str, workspaces: list[dict]) -> None:
    replace_file(_registry_path(user_id), json.dumps(workspaces, indent=2).encode())


def _read(user_id: str) -> list[dict] | None:
    """The saved list, or None when there is none. A damaged file is kept under another name."""
    path = _registry_path(user_id)
    try:
        with open(path, encoding="utf-8") as file:
            workspaces = json.load(file)
        if isinstance(workspaces, list):
            return workspaces
    except FileNotFoundError:
        return None
    except ValueError as error:
        logger.error("The workspace list of user %s is damaged: %s", user_id, error)
    os.replace(path, f"{path}.damaged-{uuid.uuid4().hex[:8]}")
    return None


def _add_default(user_id: str, workspaces: list[dict]) -> None:
    workspaces.append(_entry("default", "Default Workspace"))
    os.makedirs(workspace_root(user_id, "default"), exist_ok=True)


def load_registry(user_id: str) -> list[dict]:
    """All workspaces of the user. The first time, it lists the folders that exist or makes a default one."""
    with _locks[user_id]:
        folder = user_folder(user_id)
        os.makedirs(folder, exist_ok=True)
        workspaces = _read(user_id)
        if workspaces is not None:
            return workspaces
        with os.scandir(folder) as found:
            workspaces = [
                _entry(item.name, item.name.replace("-", " ").replace("_", " ").title())
                for item in found
                if item.is_dir(follow_symlinks=False) and not item.name.startswith(".")
            ]
        if not workspaces:
            _add_default(user_id, workspaces)
        _save(user_id, workspaces)
        return workspaces


@contextmanager
def change_registry(user_id: str) -> Iterator[list[dict]]:
    """Gives the list to change in place and saves it, unless the block raises an error."""
    with _locks[user_id]:
        workspaces = load_registry(user_id)
        yield workspaces
        _save(user_id, workspaces)


def list_workspaces(user_id: str) -> list[dict]:
    """List all workspaces for a user with their file counts."""
    return [
        {
            "id": entry["id"],
            "name": entry.get("name", entry["id"]),
            "created_at": entry.get("created_at", _now_iso()),
            "updated_at": entry.get("updated_at", _now_iso()),
            "file_count": count_files(user_id, entry["id"]),
        }
        for entry in load_registry(user_id)
    ]


def _clean_name(name: str) -> str:
    if not name.strip():
        raise ValueError("Workspace name cannot be empty.")
    return name.strip()


def create_workspace(user_id: str, name: str) -> dict:
    """Create a new workspace directory and add it to the list."""
    name = _clean_name(name)
    with change_registry(user_id) as workspaces:
        workspace_id = re.sub(r"[^a-zA-Z0-9_-]", "-", name.lower()).strip("-") or "workspace"
        if workspace_id in {entry["id"] for entry in workspaces}:
            workspace_id = f"{workspace_id}-{uuid.uuid4().hex[:6]}"
        os.makedirs(workspace_root(user_id, workspace_id), exist_ok=True)
        created = _entry(workspace_id, name)
        workspaces.append(created)
    return {**created, "file_count": 0}


def rename_workspace(user_id: str, workspace_id: str, new_name: str) -> dict:
    """Rename a workspace's display name."""
    name = _clean_name(new_name)
    workspace_id = sanitize_workspace_id(workspace_id)
    with change_registry(user_id) as workspaces:
        entry = next((item for item in workspaces if item["id"] == workspace_id), None)
        if entry is None:
            raise FileNotFoundError(f"Workspace '{workspace_id}' not found.")
        entry.update(name=name, updated_at=_now_iso())
    return {**entry, "file_count": count_files(user_id, workspace_id)}


def delete_workspace(user_id: str, workspace_id: str) -> bool:
    """Delete a workspace directory and its files. The user always keeps at least one workspace."""
    workspace_id = sanitize_workspace_id(workspace_id)
    with change_registry(user_id) as workspaces:
        entry = next((item for item in workspaces if item["id"] == workspace_id), None)
        if entry is None:
            return False
        shutil.rmtree(workspace_root(user_id, workspace_id), ignore_errors=True)
        workspaces.remove(entry)
        if not workspaces:
            _add_default(user_id, workspaces)
    return True
