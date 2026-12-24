"""Uploaded avatar models on disk."""

import json
import os
import re
import uuid
import zipfile
from io import BytesIO

from app.core.config import settings
from app.repositories.workspace_files.paths import is_inside, replace_file

MAX_UPLOAD_BYTES = 12 * 1024 * 1024
MAX_SINGLE_BYTES = 8 * 1024 * 1024
_FOLDER = "avatars"


def _user_folder(user_id: str) -> str:
    return os.path.join(os.path.abspath(settings.workspace_storage_path), _FOLDER, user_id)


def _check_model3(data: bytes) -> None:
    try:
        json.loads(data)
    except ValueError:
        raise ValueError("Invalid model3.json — not valid JSON") from None


def _check_zip(data: bytes) -> None:
    try:
        with zipfile.ZipFile(BytesIO(data)) as archive:
            names = archive.namelist()
    except zipfile.BadZipFile:
        raise ValueError("Invalid zip file") from None
    if sum(name.lower().endswith(".model3.json") for name in names) != 1:
        raise ValueError("Zip must contain exactly one .model3.json")
    if any(".." in name or name.startswith("/") or ":\\" in name for name in names):
        raise ValueError("Zip contains unsafe path")


def renderer_for(filename: str, data: bytes) -> str:
    """Check an uploaded model; returns what draws it: ``vrm`` or ``live2d``."""
    if len(data) > MAX_UPLOAD_BYTES:
        raise ValueError("File too large — max 12MB")
    name = filename.lower()
    if name.endswith(".zip"):
        _check_zip(data)
        return "live2d"
    if not name.endswith((".model3.json", ".vrm", ".glb", ".gltf")):
        raise ValueError("Unsupported file type — use .vrm, .glb, .gltf, .model3.json or .zip")
    if len(data) > MAX_SINGLE_BYTES:
        raise ValueError("Model too large — max 8MB for single file")
    if name.endswith(".model3.json"):
        _check_model3(data)
        return "live2d"
    return "vrm"


def save(user_id: str, filename: str, data: bytes) -> tuple[str, str]:
    """Returns a random id and the name of the stored file, which starts with that id."""
    clean = re.sub(r"[^a-zA-Z0-9._-]", "_", re.split(r"[/\\]", filename)[-1])[:120]
    file_id = uuid.uuid4().hex
    stored = f"{file_id}_{clean}"
    os.makedirs(_user_folder(user_id), exist_ok=True)
    replace_file(os.path.join(_user_folder(user_id), stored), data)
    return file_id, stored


def path_of(user_id: str, stored: str) -> str | None:
    folder = _user_folder(user_id)
    path = os.path.join(folder, stored)
    return path if os.path.isfile(path) and is_inside(os.path.dirname(folder), path) else None


def delete(user_id: str, file_id: str) -> None:
    folder = _user_folder(user_id)
    for name in os.listdir(folder) if os.path.isdir(folder) else []:
        if name.startswith(f"{file_id}_"):
            os.remove(os.path.join(folder, name))
