"""Studio repository — single responsibility: Studio project metadata on top of workspaces.

Studio projects are regular code workspaces (same disk isolation as
``workspace_files``) flagged with ``type: "studio"`` plus builder metadata
(template, stack, DB preference, build status, plan, git state). Metadata is
persisted in the same per-user ``.workspaces.json`` file so both features stay
in sync.
"""

import os
import shutil
import uuid
from datetime import datetime, timezone

from app.repositories import workspace_files as ws_repo

STUDIO_TYPE = "studio"

_STUDIO_DEFAULTS = {
    "description": "",
    "template_id": None,
    "stack": "",
    "db_preference": "sqlite",
    "auth_enabled": False,
    "build_status": "draft",
    "plan_status": "none",
    "plan": None,
    "git_initialized": False,
    "github_repo_url": None,
    "published_template_id": None,
    "published_slug": None,
    "published_url": None,
    "preview_status": "unavailable",
    "last_activity": None,
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _with_studio_defaults(entry: dict) -> dict:
    merged = {**entry, **{k: entry.get(k, v) for k, v in _STUDIO_DEFAULTS.items()}}
    merged.setdefault("type", "default")
    return merged


def get_studio_project(user_id: str, workspace_id: str) -> dict:
    """Return one studio project (metadata + file count) or raise FileNotFoundError."""
    workspaces = ws_repo.load_registry(user_id)
    ws_id = ws_repo.sanitize_workspace_id(workspace_id)
    for entry in workspaces:
        if entry.get("id") == ws_id and entry.get("type") == STUDIO_TYPE:
            project = _with_studio_defaults(entry)
            project["file_count"] = ws_repo.count_files(user_id, ws_id)
            return project
    raise FileNotFoundError(f"Studio project '{workspace_id}' not found.")


def list_studio_projects(user_id: str) -> list[dict]:
    """List all studio projects for a user, newest first."""
    workspaces = ws_repo.load_registry(user_id)
    projects = []
    for entry in workspaces:
        if entry.get("type") != STUDIO_TYPE:
            continue
        project = _with_studio_defaults(entry)
        project["file_count"] = ws_repo.count_files(user_id, entry["id"])
        projects.append(project)
    projects.sort(key=lambda p: p.get("created_at", ""), reverse=True)
    return projects


def create_studio_project(
    user_id: str,
    name: str,
    *,
    description: str = "",
    template_id: str | None = None,
    stack: str = "",
    db_preference: str = "sqlite",
    auth_enabled: bool = False,
) -> dict:
    """Create a new studio workspace directory with builder metadata."""
    name_clean = name.strip()
    if not name_clean:
        raise ValueError("Project name cannot be empty.")

    ws_id = str(uuid.uuid4())
    os.makedirs(ws_repo.workspace_root(user_id, ws_id), exist_ok=True)

    now = _now_iso()
    project = {
        "id": ws_id,
        "name": name_clean,
        "type": STUDIO_TYPE,
        "description": description.strip(),
        "template_id": template_id,
        "stack": stack,
        "db_preference": db_preference,
        "auth_enabled": auth_enabled,
        "created_at": now,
        "updated_at": now,
        "last_activity": {"type": "created", "label": "Project created", "occurred_at": now},
        "preview_status": "unavailable",
    }
    with ws_repo.change_registry(user_id) as workspaces:
        workspaces.append(project)
    return {**_with_studio_defaults(project), "file_count": 0}


def update_studio_project(user_id: str, workspace_id: str, updates: dict) -> dict:
    """Patch editable studio fields; returns the updated project."""
    ws_id = ws_repo.sanitize_workspace_id(workspace_id)
    allowed = (
        "name",
        "description",
        "db_preference",
        "auth_enabled",
        "build_status",
        "plan_status",
        "plan",
        "git_initialized",
        "github_repo_url",
        "published_template_id",
        "published_slug",
        "published_url",
        "stack",
        "template_id",
        "preview_status",
        "last_activity",
    )
    with ws_repo.change_registry(user_id) as workspaces:
        target = next((w for w in workspaces if w.get("id") == ws_id and w.get("type") == STUDIO_TYPE), None)
        if target is None:
            raise FileNotFoundError(f"Studio project '{workspace_id}' not found.")
        target.update({key: updates[key] for key in allowed if updates.get(key) is not None})
        target["updated_at"] = _now_iso()

    project = _with_studio_defaults(target)
    project["file_count"] = ws_repo.count_files(user_id, ws_id)
    return project


def delete_studio_project(user_id: str, workspace_id: str) -> bool:
    """Delete a studio project (directory + metadata). Returns True if deleted."""
    ws_id = ws_repo.sanitize_workspace_id(workspace_id)
    with ws_repo.change_registry(user_id) as workspaces:
        target = next((w for w in workspaces if w.get("id") == ws_id and w.get("type") == STUDIO_TYPE), None)
        if target is None:
            return False
        shutil.rmtree(ws_repo.workspace_root(user_id, ws_id), ignore_errors=True)
        workspaces.remove(target)
    return True


def publish_as_template(user_id: str, workspace_id: str) -> str:
    """Mark a studio project as a reusable personal template. Returns template id."""
    template_id = f"custom-{ws_repo.sanitize_workspace_id(workspace_id)}"
    update_studio_project(
        user_id,
        workspace_id,
        {"published_template_id": template_id},
    )
    return template_id


def find_template_source(user_id: str, template_id: str) -> dict:
    """Find the studio project published under the given custom template id."""
    projects = list_studio_projects(user_id)
    for project in projects:
        if project.get("published_template_id") == template_id:
            return project
    raise FileNotFoundError(f"Template '{template_id}' not found.")
