"""Backend-hosted updater service — file-based manifests under static/updates.

Design per ADR 0004: manifests are JSON files written by build scripts
to SERVER_STATIC_UPDATES_DIR (default server/static/updates). No DB,
no auth for reads. Semver comparison via lightweight parser to avoid
extra deps (packaging not required). OTA bundles are optional.

Manifests:
- latest.json (Tauri updater v1Compatible)
- android.json (custom)
- bundles/latest.json (OTA)
"""

from __future__ import annotations

import logging
import json
import os
import re
from pathlib import Path

from app.core.config import settings

logger = logging.getLogger(__name__)

UPDATES_DIR = Path(settings.updates_dir or Path(__file__).resolve().parents[2] / "static" / "updates")
# Cache parsed manifest JSON keyed by file path -> ((mtime_ns, size), parsed_dict)
# so repeated update checks avoid disk reads and JSON decoding unless the file changed.
_manifest_cache: dict[str, tuple[tuple[int, int], dict]] = {}


def _ensure_dir() -> None:
    try:
        UPDATES_DIR.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        logger.warning("Could not create the updates folder %s: %s", UPDATES_DIR, error)


def _read_json(path: Path) -> dict | None:
    try:
        st = path.stat()
    except OSError:
        _manifest_cache.pop(str(path), None)
        return None
    stamp = (st.st_mtime_ns, st.st_size)
    key = str(path)
    cached = _manifest_cache.get(key)
    if cached is not None and cached[0] == stamp:
        return cached[1]
    try:
        parsed = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(parsed, dict):
            _manifest_cache[key] = (stamp, parsed)
        return parsed
    except Exception:
        return None


def load_tauri_manifest() -> dict | None:
    _ensure_dir()
    return _read_json(UPDATES_DIR / "latest.json")


def load_android_manifest() -> dict | None:
    _ensure_dir()
    return _read_json(UPDATES_DIR / "android.json")


def load_ota_manifest() -> dict | None:
    _ensure_dir()
    return _read_json(UPDATES_DIR / "bundles" / "latest.json")


def _parse_semver(v: str) -> tuple[int, ...]:
    """Coarse semver parser: splits on . - + and extracts leading ints.
    Handles 0.1.0, 0.1.0-beta, v0.1.0. Non-numeric suffix ignored for comparison.
    """
    s = (v or "").strip().lstrip("vV")
    # keep only numeric dot parts before -/+
    s = re.split(r"[-+]", s, maxsplit=1)[0]
    parts: list[int] = []
    for p in s.split("."):
        m = re.match(r"(\d+)", p)
        parts.append(int(m.group(1)) if m else 0)
    # pad to 3
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts)


def is_newer(latest: str, current: str) -> bool:
    try:
        return _parse_semver(latest) > _parse_semver(current)
    except Exception:
        return latest.strip() != current.strip()


def _public_base_url() -> str:
    # Prefer API_BASE_URL or FRONTEND_URL host; fallback to relative /updates
    base = os.getenv("API_BASE_URL") or os.getenv("PUBLIC_UPDATES_BASE_URL") or ""
    if base:
        base = base.rstrip("/")
        # API_BASE_URL is like https://api.stride.susindran.in
        # Ensure we use /updates or /api/v1/updates/latest.json already handled via route,
        # but for artifact URLs we return absolute https://host/updates/<file>
        # If base already includes /api/v1, strip it for static alias
        if base.endswith("/api/v1"):
            base = base[: -len("/api/v1")]
        return base
    # Fallback: use FRONTEND_URL host if it is not localhost
    front = getattr(settings, "frontend_url", "") or ""
    if front and "localhost" not in front and "127.0.0.1" not in front:
        return front.rstrip("/")
    return ""


def absolute_updates_url(filename: str) -> str:
    base = _public_base_url()
    if base:
        return f"{base}/updates/{filename.lstrip('/')}"
    return f"/updates/{filename.lstrip('/')}"
