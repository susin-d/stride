"""Adds browser security headers to every HTTP response."""

from functools import lru_cache

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import settings

_COMMON_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "geolocation=(), microphone=(self), camera=(self)",
}
_PAGE_HEADERS = {
    "X-Frame-Options": "SAMEORIGIN",
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self' 'unsafe-inline' https://accounts.google.com; "
        "style-src 'self' 'unsafe-inline'; frame-ancestors 'self'; object-src 'none'; base-uri 'self'"
    ),
}
_HSTS = "max-age=63072000; includeSubDomains; preload"

_STANDARD_HEADER_PAIRS: tuple[tuple[bytes, bytes], ...] = tuple(
    (k.lower().encode("latin-1"), v.encode("latin-1"))
    for k, v in {**_COMMON_HEADERS, **_PAGE_HEADERS}.items()
)
_STUDIO_BASE_HEADER_PAIRS: tuple[tuple[bytes, bytes], ...] = (
    (b"x-content-type-options", b"nosniff"),
    (b"permissions-policy", b"geolocation=(), microphone=(self), camera=(self)"),
    # The address may contain a signed preview token
    (b"referrer-policy", b"no-referrer"),
)
_STANDARD_HEADER_KEYS: frozenset[bytes] = frozenset(k for k, _ in _STANDARD_HEADER_PAIRS)
_STUDIO_HEADER_KEYS: frozenset[bytes] = frozenset(
    {*(k for k, _ in _STUDIO_BASE_HEADER_PAIRS), b"content-security-policy"}
)
_HSTS_PAIR: tuple[bytes, bytes] = (b"strict-transport-security", _HSTS.encode("latin-1"))


def _is_studio_hosted_path(path: str) -> bool:
    """Return whether a request serves a Studio preview or published site document."""
    prefix = f"{settings.api_v1_prefix.rstrip('/')}/studio/"
    return path.startswith(f"{prefix}preview/") or path.startswith(f"{prefix}sites/")


@lru_cache(maxsize=8)
def _studio_preview_frame_ancestors_cached(frontend_url: str, cors_origins: tuple[str, ...]) -> str:
    origins = {"'self'", "http://localhost:5173", "http://127.0.0.1:5173"}
    origins.update(
        origin.rstrip("/")
        for origin in (frontend_url, *cors_origins)
        if origin.startswith(("http://", "https://"))
    )
    return " ".join(sorted(origins))


def _studio_preview_frame_ancestors() -> str:
    """Build the narrow frame policy required by the cross-origin preview iframe."""
    return _studio_preview_frame_ancestors_cached(settings.frontend_url, tuple(settings.cors_origins))


@lru_cache(maxsize=8)
def _preview_policy_bytes(frontend_url: str, cors_origins: tuple[str, ...]) -> bytes:
    ancestors = _studio_preview_frame_ancestors_cached(frontend_url, cors_origins)
    return (
        "sandbox allow-scripts allow-forms allow-modals allow-popups allow-popups-to-escape-sandbox; "
        "default-src 'self' 'unsafe-inline' 'unsafe-eval' https: data: blob:; "
        "script-src 'self' 'unsafe-inline' 'unsafe-eval' https: data: blob:; "
        "connect-src 'self' https: wss: data: blob:; "
        "img-src 'self' https: data: blob:; media-src 'self' https: data: blob:; font-src 'self' https: data:; "
        "style-src 'self' 'unsafe-inline' https:; "
        f"frame-ancestors {ancestors}; object-src 'none'; base-uri 'self'"
    ).encode("latin-1")


def _preview_policy() -> str:
    """Generated pages run in an isolated sandbox; any framework bundle or HTTPS CDN asset may load."""
    return _preview_policy_bytes(settings.frontend_url, tuple(settings.cors_origins)).decode("latin-1")


class SecurityHeadersMiddleware:
    """Pure ASGI: BaseHTTPMiddleware would run every request in an extra task and copy each streamed chunk."""

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        is_https = scope.get("scheme") == "https"
        is_studio = _is_studio_hosted_path(scope["path"])

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                raw_headers = message.get("headers", [])
                if is_studio:
                    replace_keys = _STUDIO_HEADER_KEYS | ({b"strict-transport-security"} if is_https else set())
                    headers = [pair for pair in raw_headers if pair[0] not in replace_keys]
                    headers.extend(_STUDIO_BASE_HEADER_PAIRS)
                    headers.append(
                        (
                            b"content-security-policy",
                            _preview_policy_bytes(settings.frontend_url, tuple(settings.cors_origins)),
                        )
                    )
                else:
                    replace_keys = _STANDARD_HEADER_KEYS | ({b"strict-transport-security"} if is_https else set())
                    headers = [pair for pair in raw_headers if pair[0] not in replace_keys]
                    headers.extend(_STANDARD_HEADER_PAIRS)
                if is_https:
                    headers.append(_HSTS_PAIR)
                message = {**message, "headers": headers}
            await send(message)

        await self.app(scope, receive, send_with_headers)
