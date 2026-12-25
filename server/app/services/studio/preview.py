"""Studio preview service — single responsibility: signed preview URLs + static serving."""

import json
import mimetypes
import os
import re

from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from app.core.config import settings
from app.repositories.workspace_files import safe_path, workspace_root
from app.repositories.workspace_files.paths import is_inside
from app.services.sandboxed_page import with_page_storage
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


_BUILD_SCRIPTS = ("build", "generate", "export")
# Rewrite root-relative asset paths (src="/assets/...", href="/favicon.svg") when served
# under a path prefix like /api/v1/studio/preview/<token>/ so any framework works without base:'./'.
_ROOT_ATTR_RE = re.compile(
    r"""(\b(?:src|href|action|poster)=["'])/(?!/)([^"']*["'])""",
    re.IGNORECASE,
)


def _iter_build_dirs(root: str) -> list[str]:
    """Return candidate build directories in priority order, including Angular nested dist/<app>/browser."""
    dirs = list(PREVIEW_BUILD_DIRS)
    dist_dir = os.path.join(root, "dist")
    if os.path.isdir(dist_dir) and not os.path.isfile(os.path.join(dist_dir, PREVIEW_ENTRY_FILE)):
        try:
            for child in sorted(os.listdir(dist_dir)):
                nested_browser = os.path.join("dist", child, "browser")
                nested_app = os.path.join("dist", child)
                if os.path.isfile(os.path.join(root, nested_browser, PREVIEW_ENTRY_FILE)):
                    dirs.insert(0, nested_browser)
                elif os.path.isfile(os.path.join(root, nested_app, PREVIEW_ENTRY_FILE)):
                    dirs.insert(0, nested_app)
        except OSError:
            pass
    return dirs


def needs_build(user_id: str, workspace_id: str) -> bool:
    """Whether the project shows nothing before it was built, such as a React/Vue/Next/Astro app."""
    root = workspace_root(user_id, workspace_id)
    if any(os.path.isfile(os.path.join(root, folder, PREVIEW_ENTRY_FILE)) for folder in _iter_build_dirs(root)):
        return False
    try:
        with open(os.path.join(root, "package.json"), encoding="utf-8") as file:
            scripts = json.load(file).get("scripts") or {}
            return any(scripts.get(name) for name in _BUILD_SCRIPTS)
    except (OSError, ValueError, AttributeError):
        return False


def has_build_output(user_id: str, workspace_id: str) -> bool:
    """True when a build output directory or root entry file exists."""
    root = workspace_root(user_id, workspace_id)
    for build_dir in _iter_build_dirs(root):
        candidate = os.path.join(root, build_dir, PREVIEW_ENTRY_FILE)
        if os.path.isfile(candidate):
            return True
    return os.path.isfile(os.path.join(root, PREVIEW_ENTRY_FILE))


def _rewrite_root_relative_html(html: str, path_prefix: str) -> str:
    """Rewrite root-relative HTML asset paths to the active path prefix."""
    prefix = path_prefix.rstrip("/")
    if not prefix:
        return html
    return _ROOT_ATTR_RE.sub(rf"\1{prefix}/\2", html)


def _read_entry_fallback(user_id: str, workspace_id: str) -> bytes | None:
    """Return the resolved entry index.html bytes if one exists, else None."""
    root = workspace_root(user_id, workspace_id)
    for build_dir in _iter_build_dirs(root):
        try:
            full_path = safe_path(
                user_id, os.path.join(build_dir, PREVIEW_ENTRY_FILE), workspace_id
            )
            if os.path.isfile(full_path):
                with open(full_path, "rb") as handle:
                    return handle.read()
        except (ValueError, FileNotFoundError):
            continue
    try:
        full_path = safe_path(user_id, PREVIEW_ENTRY_FILE, workspace_id)
        if os.path.isfile(full_path):
            with open(full_path, "rb") as handle:
                return handle.read()
    except (ValueError, FileNotFoundError):
        pass
    return None


def _resolve_preview_file(user_id: str, workspace_id: str, file_path: str) -> tuple[bytes, str]:
    """Resolve a preview request path to (file bytes, resolved_path), preferring build output dirs.

    Resolution order:
      1. Build output dirs (dist, build, out, .output/public, etc.) + <path>
      2. <path> at the workspace root
      3. SPA client-side route fallback to index.html when path has no file extension
    """
    clean_path = (file_path or "").lstrip("/")
    if not clean_path:
        clean_path = PREVIEW_ENTRY_FILE

    root = workspace_root(user_id, workspace_id)
    build_dirs = _iter_build_dirs(root)
    candidates: list[str] = []
    is_entry = clean_path == PREVIEW_ENTRY_FILE
    for build_dir in build_dirs:
        candidates.append(os.path.join(build_dir, clean_path))
    candidates.append(clean_path)
    candidates += [os.path.join(candidate, PREVIEW_ENTRY_FILE) for candidate in candidates]

    last_error: FileNotFoundError | None = None
    for candidate in candidates:
        try:
            full_path = safe_path(user_id, candidate, workspace_id)
            if os.path.isfile(full_path):
                with open(full_path, "rb") as handle:
                    return handle.read(), candidate
        except ValueError as error:  # path traversal attempt
            last_error = FileNotFoundError(str(error))
        except FileNotFoundError as error:
            last_error = error

    # Entry or SPA route fallback (paths without a file extension like /about or /dashboard)
    has_extension = bool(os.path.splitext(clean_path)[1])
    if is_entry or not has_extension:
        entry_bytes = _read_entry_fallback(user_id, workspace_id)
        if entry_bytes is not None:
            return entry_bytes, PREVIEW_ENTRY_FILE

    if is_entry:
        # Root fallback: find any .html file in the workspace (e.g. hello.html, app.html)
        for item in sorted(os.listdir(root)) if os.path.isdir(root) else []:
            candidate_file = os.path.join(root, item)
            if item.lower().endswith(".html") and os.path.isfile(candidate_file) and is_inside(root, candidate_file):
                with open(candidate_file, "rb") as handle:
                    return handle.read(), item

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
        return placeholder, PREVIEW_ENTRY_FILE

    raise last_error or FileNotFoundError(f"Preview file not found: {file_path}")


def read_preview_file(
    user_id: str,
    workspace_id: str,
    file_path: str,
    *,
    path_prefix: str = "",
    inject_page_storage: bool = True,
) -> tuple[bytes, str]:
    """Return (bytes, media_type) for a preview or published site path."""
    data, resolved_path = _resolve_preview_file(user_id, workspace_id, file_path)
    extension = os.path.splitext(resolved_path)[1].lower() or ".html"
    media_type = _MEDIA_TYPES.get(extension) or mimetypes.guess_type(resolved_path)[0] or "application/octet-stream"
    if media_type == "text/html":
        html = data.decode("utf-8", errors="replace")
        if path_prefix:
            html = _rewrite_root_relative_html(html, path_prefix)
        if inject_page_storage:
            html = with_page_storage(html)
        data = html.encode("utf-8")
    return data, media_type
