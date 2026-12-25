"""Studio preview service — single responsibility: signed preview URLs + static serving."""

import json
import mimetypes
import os
import re

from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from app.core.config import settings
from app.repositories.workspace_files import safe_path, workspace_root
from app.repositories.workspace_files.paths import is_inside
from app.services.studio.constants import (
    PREVIEW_BUILD_DIRS,
    PREVIEW_ENTRY_FILE,
    PREVIEW_TOKEN_MAX_AGE_SECONDS,
    PREVIEW_TOKEN_SALT,
    studio_preview_domain,
)


# The system's own table can be wrong, for example on Windows, and browsers refuse scripts of another type
_MEDIA_TYPES = {
    ".css": "text/css",
    ".html": "text/html",
    ".js": "text/javascript",
    ".json": "application/json",
    ".mjs": "text/javascript",
    ".svg": "image/svg+xml",
    ".wasm": "application/wasm",
    ".webmanifest": "application/manifest+json",
}
# Previews run without an origin of their own, where the browser's storage throws an error.
# Pages that use it get one that lasts until they are loaded again.
_STORAGE_SCRIPT = b"""<script>(function(){function make(){var d={};return new Proxy({
getItem:function(k){return Object.prototype.hasOwnProperty.call(d,k)?d[k]:null},setItem:function(k,v){d[k]=String(v)},
removeItem:function(k){delete d[k]},clear:function(){d={}},key:function(i){return Object.keys(d)[i]||null}},{
get:function(t,k){return k==='length'?Object.keys(d).length:k in t?t[k]:d[k]},set:function(t,k,v){d[k]=String(v);return true},
deleteProperty:function(t,k){delete d[k];return true},ownKeys:function(){return Object.keys(d)},
getOwnPropertyDescriptor:function(t,k){return k in d?{value:d[k],enumerable:true,configurable:true}:undefined}})}
['localStorage','sessionStorage'].forEach(function(n){try{window[n]}catch(e){
Object.defineProperty(window,n,{value:make(),configurable:true})}})})()</script>"""
_HEAD_START = re.compile(rb"<head(\s[^>]*)?>", re.IGNORECASE)


class PreviewTokenError(ValueError):
    """Raised when a preview token is invalid or expired."""


def _serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(settings.auth_secret_key, salt=PREVIEW_TOKEN_SALT)


def create_preview_token(user_id: str, workspace_id: str) -> str:
    """Sign a short payload token granting read-only preview access."""
    return _serializer().dumps({"u": user_id, "w": workspace_id})


def resolve_preview_token(token: str) -> tuple[str, str]:
    """Verify a preview token and return (user_id, workspace_id)."""
    try:
        payload = _serializer().loads(token, max_age=PREVIEW_TOKEN_MAX_AGE_SECONDS)
    except SignatureExpired as error:
        raise PreviewTokenError("Preview link expired. Start the preview again.") from error
    except BadSignature as error:
        raise PreviewTokenError("Invalid preview link.") from error
    return payload["u"], payload["w"]


def build_preview_url(user_id: str, workspace_id: str) -> dict:
    """Build the iframe-ready preview URL for a studio project.

    Prefers ``{token}.{preview_domain}`` when configured (wildcard DNS + TLS),
    otherwise falls back to the API path URL which works everywhere.
    """
    token = create_preview_token(user_id, workspace_id)
    domain = studio_preview_domain()
    if domain:
        url = f"https://{token}.{domain.rstrip('/')}/{PREVIEW_ENTRY_FILE}"
    else:
        url = f"{settings.api_v1_prefix}/studio/preview/{token}/{PREVIEW_ENTRY_FILE}"
    return {"preview_url": url, "token": token}


def needs_build(user_id: str, workspace_id: str) -> bool:
    """Whether the project shows nothing before it was built, such as a React app."""
    root = workspace_root(user_id, workspace_id)
    if any(os.path.isfile(os.path.join(root, folder, PREVIEW_ENTRY_FILE)) for folder in PREVIEW_BUILD_DIRS):
        return False
    try:
        with open(os.path.join(root, "package.json"), encoding="utf-8") as file:
            return "build" in (json.load(file).get("scripts") or {})
    except (OSError, ValueError, AttributeError):
        return False


def has_build_output(user_id: str, workspace_id: str) -> bool:
    """True when a build output directory with an entry file exists."""
    root = workspace_root(user_id, workspace_id)
    for build_dir in PREVIEW_BUILD_DIRS:
        candidate = os.path.join(root, build_dir, PREVIEW_ENTRY_FILE)
        if os.path.isfile(candidate):
            return True
    return os.path.isfile(os.path.join(root, PREVIEW_ENTRY_FILE))


def _resolve_preview_file(user_id: str, workspace_id: str, file_path: str) -> bytes:
    """Resolve a preview request path to file bytes, preferring build output dirs.

    Resolution order for ``index.html``-style requests:
      1. dist/build/out/public/<path>
      2. <path> at the workspace root
    Asset requests (non-entry paths) hit build dirs first, then root.
    """
    clean_path = (file_path or "").lstrip("/")
    if not clean_path:
        clean_path = PREVIEW_ENTRY_FILE

    candidates: list[str] = []
    is_entry = clean_path == PREVIEW_ENTRY_FILE
    for build_dir in PREVIEW_BUILD_DIRS:
        candidates.append(os.path.join(build_dir, clean_path))
    candidates.append(clean_path)
    candidates += [os.path.join(candidate, PREVIEW_ENTRY_FILE) for candidate in candidates]

    last_error: FileNotFoundError | None = None
    for candidate in candidates:
        try:
            full_path = safe_path(user_id, candidate, workspace_id)
            if os.path.isfile(full_path):
                with open(full_path, "rb") as handle:
                    return handle.read()
        except ValueError as error:  # path traversal attempt
            last_error = FileNotFoundError(str(error))
        except FileNotFoundError as error:
            last_error = error

    # Entry fallback: any build dir index even when the exact path missed.
    if is_entry:
        for build_dir in PREVIEW_BUILD_DIRS:
            try:
                full_path = safe_path(
                    user_id, os.path.join(build_dir, PREVIEW_ENTRY_FILE), workspace_id
                )
                if os.path.isfile(full_path):
                    with open(full_path, "rb") as handle:
                        return handle.read()
            except (ValueError, FileNotFoundError) as error:
                last_error = error

        # Root fallback: find any .html file in the workspace (e.g. hello.html, app.html)
        root = workspace_root(user_id, workspace_id)
        for item in sorted(os.listdir(root)) if os.path.isdir(root) else []:
            candidate_file = os.path.join(root, item)
            if item.lower().endswith(".html") and os.path.isfile(candidate_file) and is_inside(root, candidate_file):
                with open(candidate_file, "rb") as handle:
                    return handle.read()

        # Friendly placeholder if workspace has no HTML files yet
        placeholder = (
            b"<!DOCTYPE html><html><head><meta charset='utf-8'>"
            b"<title>Studio Preview</title>"
            b"<style>body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;"
            b"background:#121212;color:#ffffff;display:flex;flex-direction:column;"
            b"align-items:center;justify-content:center;height:100vh;margin:0;text-align:center;padding:1.5rem;}"
            b"h2{margin:0 0 0.5rem;font-size:1.2rem;}p{color:#a1a1aa;font-size:0.9rem;margin:0;}"
            b"code{background:#27272a;padding:0.2rem 0.4rem;border-radius:4px;color:#ffffff;}</style></head>"
            b"<body><h2>No HTML entry file found</h2>"
            b"<p>Ask Eve in chat to build a page or create an <code>index.html</code> file.</p></body></html>"
        )
        return placeholder

    raise last_error or FileNotFoundError(f"Preview file not found: {file_path}")


def read_preview_file(user_id: str, workspace_id: str, file_path: str) -> tuple[bytes, str]:
    """Return (bytes, media_type) for a preview path."""
    data = _resolve_preview_file(user_id, workspace_id, file_path)
    extension = os.path.splitext(file_path)[1].lower() or ".html"
    media_type = _MEDIA_TYPES.get(extension) or mimetypes.guess_type(file_path)[0] or "application/octet-stream"
    if media_type == "text/html":
        data = _HEAD_START.sub(lambda head: head[0] + _STORAGE_SCRIPT, data, count=1)
    return data, media_type
