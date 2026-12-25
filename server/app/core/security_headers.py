"""Adds browser security headers to every HTTP response."""

from starlette.datastructures import MutableHeaders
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


def _is_studio_hosted_path(path: str) -> bool:
    """Return whether a request serves a Studio preview or published site document."""
    prefix = f"{settings.api_v1_prefix.rstrip('/')}/studio/"
    return path.startswith(f"{prefix}preview/") or path.startswith(f"{prefix}sites/")


def _studio_preview_frame_ancestors() -> str:
    """Build the narrow frame policy required by the cross-origin preview iframe."""
    origins = {"'self'", "http://localhost:5173", "http://127.0.0.1:5173"}
    origins.update(
        origin.rstrip("/")
        for origin in [settings.frontend_url, *settings.cors_origins]
        if origin.startswith(("http://", "https://"))
    )
    return " ".join(sorted(origins))


def _preview_policy() -> str:
    """Generated pages run in an isolated sandbox; any framework bundle or HTTPS CDN asset may load."""
    return (
        "sandbox allow-scripts allow-forms allow-modals allow-popups allow-popups-to-escape-sandbox; "
        "default-src 'self' 'unsafe-inline' 'unsafe-eval' https: data: blob:; "
        "script-src 'self' 'unsafe-inline' 'unsafe-eval' https: data: blob:; "
        "connect-src 'self' https: wss: data: blob:; "
        "img-src 'self' https: data: blob:; media-src 'self' https: data: blob:; font-src 'self' https: data:; "
        "style-src 'self' 'unsafe-inline' https:; "
        f"frame-ancestors {_studio_preview_frame_ancestors()}; object-src 'none'; base-uri 'self'"
    )


class SecurityHeadersMiddleware:
    """Pure ASGI: BaseHTTPMiddleware would run every request in an extra task and copy each streamed chunk."""

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers.update(_COMMON_HEADERS)
                if scope.get("scheme") == "https":
                    headers["Strict-Transport-Security"] = _HSTS
                if _is_studio_hosted_path(scope["path"]):
                    headers["Content-Security-Policy"] = _preview_policy()
                    # The address may contain a signed preview token
                    headers["Referrer-Policy"] = "no-referrer"
                else:
                    headers.update(_PAGE_HEADERS)
            await send(message)

        await self.app(scope, receive, send_with_headers)
