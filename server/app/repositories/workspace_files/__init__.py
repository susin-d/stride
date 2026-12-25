"""Code workspaces on disk: a folder per user, and in it a folder per workspace.

- ``paths``: where things are, and keeping paths inside their workspace
- ``registry``: the user's list of workspaces
- ``files``: reading, writing and searching the files of one workspace
"""

from app.repositories.workspace_files.files import (
    count_files,
    delete_file,
    list_tree,
    read_file,
    read_file_bytes,
    search_files,
    write_file,
)
from app.repositories.workspace_files.paths import safe_path, sanitize_workspace_id, workspace_root
from app.repositories.workspace_files.registry import (
    change_registry,
    create_workspace,
    delete_workspace,
    list_workspaces,
    load_registry,
    rename_workspace,
)

__all__ = [
    "change_registry",
    "count_files",
    "create_workspace",
    "delete_file",
    "delete_workspace",
    "list_tree",
    "list_workspaces",
    "load_registry",
    "read_file",
    "read_file_bytes",
    "rename_workspace",
    "safe_path",
    "sanitize_workspace_id",
    "search_files",
    "workspace_root",
    "write_file",
]
