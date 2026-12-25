"""The files of one workspace."""

import base64
import binascii
import fnmatch
import mimetypes
import os
from collections.abc import Iterator
from datetime import datetime, timezone

from app.repositories.workspace_files.paths import is_inside, is_registry_file, replace_file, safe_path, workspace_root

_MB = 1024 * 1024
MAX_READ_BYTES = 1 * _MB
MAX_DOWNLOAD_BYTES = 50 * _MB
MAX_BINARY_WRITE_BYTES = 2 * _MB
MAX_TEXT_WRITE_BYTES = 10 * _MB
MAX_MATCHES = 100
MAX_MATCH_CHARS = 200

_SEARCHED_EXTENSIONS = {
    ".py", ".js", ".jsx", ".ts", ".tsx", ".css", ".html", ".json", ".md", ".txt",
    ".yaml", ".yml", ".toml", ".cfg", ".ini", ".sh", ".bat", ".rs", ".go", ".java",
    ".c", ".cpp", ".h", ".hpp", ".rb", ".php", ".sql", ".xml", ".csv", ".env",
    ".gitignore", ".sdignore",
}  # fmt: skip


def count_files(user_id: str, workspace_id: str) -> int:
    """Count non-directory files inside a workspace."""
    return sum(len(filenames) for _, _, filenames in os.walk(workspace_root(user_id, workspace_id)))


def _walk(root: str) -> Iterator[tuple[str, list[str], list[str]]]:
    """Folder, its folders and its files. Hidden folders and links that lead out of the workspace are left out."""
    for folder, folder_names, filenames in os.walk(root):
        folder_names[:] = [name for name in folder_names if not name.startswith(".")]
        yield folder, folder_names, [
            name
            for name in filenames
            if not is_registry_file(name)
            and (not os.path.islink(os.path.join(folder, name)) or is_inside(root, os.path.join(folder, name)))
        ]


def _relative(root: str, folder: str, name: str) -> str:
    return os.path.relpath(os.path.join(folder, name), root).replace("\\", "/")


def list_tree(user_id: str, workspace_id: str = "default") -> list[dict]:
    """Walk the specified workspace directory and return a flat list of file nodes."""
    root = workspace_root(user_id, workspace_id)
    nodes = []
    for folder, folder_names, filenames in _walk(root):
        for name in folder_names:
            nodes.append({"path": _relative(root, folder, name), "name": name, "is_directory": True, "size": 0})
        for name in filenames:
            try:
                stat = os.stat(os.path.join(folder, name))
            except OSError:  # deleted just now, or a link to nothing
                continue
            nodes.append(
                {
                    "path": _relative(root, folder, name),
                    "name": name,
                    "is_directory": False,
                    "size": stat.st_size,
                    "modified_at": datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat(),
                    "mime_type": mimetypes.guess_type(name)[0],
                }
            )
    return nodes


def read_file(user_id: str, relative_path: str, workspace_id: str = "default") -> tuple[str, int]:
    """Read file content as UTF-8 text. Returns (content, size)."""
    full_path = safe_path(user_id, relative_path, workspace_id)
    if not os.path.isfile(full_path):
        raise FileNotFoundError(f"File not found: {relative_path}")
    size = os.path.getsize(full_path)
    if size > MAX_READ_BYTES:
        raise ValueError("File too large to read (max 1MB).")
    with open(full_path, encoding="utf-8", errors="replace") as file:
        return file.read(), size


def read_file_bytes(user_id: str, relative_path: str, workspace_id: str = "default") -> bytes:
    """The unchanged content of a file, for images and downloads."""
    full_path = safe_path(user_id, relative_path, workspace_id)
    if not os.path.isfile(full_path):
        raise FileNotFoundError(f"File not found: {relative_path}")
    if os.path.getsize(full_path) > MAX_DOWNLOAD_BYTES:
        raise ValueError("File too large to download (max 50MB).")
    with open(full_path, "rb") as file:
        return file.read()


def _decode(content: str, encoding: str) -> bytes:
    if encoding != "base64":
        data = content.encode("utf-8")
        if len(data) > MAX_TEXT_WRITE_BYTES:
            raise ValueError("File too large (max 10MB).")
        return data
    try:
        data = base64.b64decode(content, validate=True)
    except (binascii.Error, ValueError):
        raise ValueError("Invalid base64 content.") from None
    if len(data) > MAX_BINARY_WRITE_BYTES:
        raise ValueError("File too large (max 2MB).")
    return data


def write_file(
    user_id: str,
    relative_path: str,
    content: str,
    encoding: str = "utf-8",
    workspace_id: str = "default",
) -> int:
    """Write content to a file. Creates parent directories as needed. Returns bytes written."""
    full_path = safe_path(user_id, relative_path, workspace_id)
    data = _decode(content, encoding)
    if os.path.isdir(full_path):
        raise ValueError(f"'{relative_path}' is a folder.")
    try:
        os.makedirs(os.path.dirname(full_path), exist_ok=True)
    except (FileExistsError, NotADirectoryError):
        raise ValueError(f"A file is in the way of the folder for '{relative_path}'.") from None
    replace_file(full_path, data)
    return len(data)


def delete_file(user_id: str, relative_path: str, workspace_id: str = "default") -> bool:
    """Delete a file and the folders that are empty without it. Returns True if deleted."""
    full_path = safe_path(user_id, relative_path, workspace_id)
    if not os.path.isfile(full_path):
        return False
    os.remove(full_path)
    parent, root = os.path.dirname(full_path), workspace_root(user_id, workspace_id)
    while parent != root and os.path.isdir(parent) and not os.listdir(parent):
        os.rmdir(parent)
        parent = os.path.dirname(parent)
    return True


def search_files(
    user_id: str,
    query: str,
    file_glob: str | None = None,
    workspace_id: str = "default",
) -> list[dict]:
    """Search for text content across workspace files. Returns matching file paths and line numbers."""
    root = workspace_root(user_id, workspace_id)
    query = query.lower()
    matches: list[dict] = []
    for folder, _, filenames in _walk(root):
        for name in filenames:
            path = _relative(root, folder, name)
            if os.path.splitext(name)[1].lower() not in _SEARCHED_EXTENSIONS:
                continue
            if file_glob and not fnmatch.fnmatch(path, file_glob):
                continue
            try:
                with open(os.path.join(folder, name), encoding="utf-8", errors="replace") as file:
                    for number, line in enumerate(file, 1):
                        if query in line.lower():
                            matches.append({"path": path, "line": number, "content": line.strip()[:MAX_MATCH_CHARS]})
                            if len(matches) >= MAX_MATCHES:
                                return matches
            except OSError:
                continue
    return matches
