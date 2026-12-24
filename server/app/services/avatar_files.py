"""Uploaded avatar models on disk.

A Live2D model is a set of files, uploaded as a zip. It stays zipped, and its files are read from there.
"""

import json
import os
import posixpath
import re
import uuid
import zipfile
from io import BytesIO

from app.core.config import settings
from app.repositories.workspace_files.paths import is_inside, replace_file

MAX_UPLOAD_BYTES = 12 * 1024 * 1024
MAX_SINGLE_BYTES = 8 * 1024 * 1024
# A small zip can hold very large files
MAX_UNPACKED_BYTES = 64 * 1024 * 1024
_FOLDER = "avatars"
_MODEL_FILE = ".model3.json"
_DEFAULT_MEDIA_TYPE = "application/octet-stream"
# The files a Live2D model consists of
_MEMBER_MEDIA_TYPES = {
    ".json": "application/json",
    ".moc3": _DEFAULT_MEDIA_TYPE,
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".wav": "audio/wav",
    ".mp3": "audio/mpeg",
    ".ogg": "audio/ogg",
}


def _user_folder(user_id: str) -> str:
    return os.path.join(os.path.abspath(settings.workspace_storage_path), _FOLDER, user_id)


def _model_name(archive: zipfile.ZipFile) -> str:
    names = [name for name in archive.namelist() if name.lower().endswith(_MODEL_FILE)]
    if len(names) != 1:
        raise ValueError("Zip must contain exactly one .model3.json")
    return names[0]


def _check_model3(archive: zipfile.ZipFile, model_name: str) -> None:
    """The model must come with the files that it cannot be drawn without."""
    try:
        references = json.loads(archive.read(model_name))["FileReferences"]
        needed = [references["Moc"], *references["Textures"]]
        paths = [posixpath.normpath(posixpath.join(posixpath.dirname(model_name), name)) for name in needed]
    except (ValueError, KeyError, TypeError):
        raise ValueError("Invalid model3.json — it must name a Moc file and Textures") from None
    missing = sorted(set(paths) - set(archive.namelist()))
    if missing:
        raise ValueError(f"The zip lacks files of the model: {', '.join(missing[:3])}")


def _check_zip(data: bytes) -> None:
    try:
        with zipfile.ZipFile(BytesIO(data)) as archive:
            if any(".." in name or name.startswith("/") or ":\\" in name for name in archive.namelist()):
                raise ValueError("Zip contains unsafe path")
            if sum(member.file_size for member in archive.infolist()) > MAX_UNPACKED_BYTES:
                raise ValueError("The files in the zip are too large — max 64MB unpacked")
            _check_model3(archive, _model_name(archive))
    except (zipfile.BadZipFile, NotImplementedError, RuntimeError):  # also unknown compression and passwords
        raise ValueError("Invalid zip file") from None


def renderer_for(filename: str, data: bytes) -> str:
    """Check an uploaded model; returns what draws it: ``vrm`` or ``live2d``."""
    if len(data) > MAX_UPLOAD_BYTES:
        raise ValueError("File too large — max 12MB")
    name = filename.lower()
    if name.endswith(".zip"):
        _check_zip(data)
        return "live2d"
    if name.endswith(_MODEL_FILE):
        raise ValueError("A .model3.json needs its other files — upload the whole model folder as a .zip")
    if not name.endswith((".vrm", ".glb", ".gltf")):
        raise ValueError("Unsupported file type — use .vrm, .glb, .gltf, or .zip for Live2D")
    if len(data) > MAX_SINGLE_BYTES:
        raise ValueError("Model too large — max 8MB for single file")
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


def model_path(user_id: str, stored: str) -> str:
    """What to load of a stored file: for a zip, the model in it."""
    path = path_of(user_id, stored)
    if path is None or not stored.lower().endswith(".zip"):
        return stored
    try:
        with zipfile.ZipFile(path) as archive:
            return f"{stored}/{_model_name(archive)}"
    except (zipfile.BadZipFile, ValueError):
        return stored


def read_member(user_id: str, stored: str, member: str) -> tuple[bytes, str] | None:
    """One file of a zipped model, and its media type."""
    path = path_of(user_id, stored)
    media_type = _MEMBER_MEDIA_TYPES.get(posixpath.splitext(member.lower())[1])
    if path is None or media_type is None:
        return None
    try:
        with zipfile.ZipFile(path) as archive:
            if archive.getinfo(member).file_size > MAX_UNPACKED_BYTES:
                return None
            return archive.read(member), media_type
    except (KeyError, zipfile.BadZipFile, NotImplementedError, RuntimeError):
        return None


def delete(user_id: str, file_id: str) -> None:
    folder = _user_folder(user_id)
    for name in os.listdir(folder) if os.path.isdir(folder) else []:
        if name.startswith(f"{file_id}_"):
            os.remove(os.path.join(folder, name))
