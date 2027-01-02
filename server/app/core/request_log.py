"""HTTP access logging — one detailed line per request (ADR 0050).

Logs method, path (no query string, so tokens in URLs never hit disk),
status, latency, client IP and device id. Health probes log at DEBUG to
avoid spamming the 7-day files from the 15s Docker healthcheck.
"""

import logging
import os
import time as _time

from app.core.app_logging import get_request_id, set_request_id
from app.core.cache import get_cache_status, get_refresh_status

logger = logging.getLogger(__name__)

HEALTH_PREFIXES = ("/health", "/api/v1/health", "/openapi.json", "/docs", "/redoc")


def _is_health_path(path: str) -> bool:
    return path == "/health" or path.startswith(HEALTH_PREFIXES[1:])


class RequestLoggingMiddleware:
    """Pure ASGI middleware so route cache context survives response logging."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        method = scope["method"]
        path = scope["path"]
        client = scope.get("client")
        client_ip = client[0] if client else "unknown"
        request_id = os.urandom(4).hex()
        request_id_bytes = request_id.encode("ascii")
        set_request_id(request_id)
        start = _time.perf_counter()
        status_code = 500

        async def send_with_metadata(message):
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message["status"]
                cache_status = get_cache_status()
                refresh_status = get_refresh_status()
                headers = list(message.get("headers", []))
                headers.append((b"x-request-id", request_id_bytes))
                headers.append(
                    (b"server-timing", f"app;dur={(_time.perf_counter() - start) * 1000:.1f}".encode("ascii"))
                )
                if cache_status != "-":
                    headers.append((b"x-cache", cache_status.encode("ascii")))
                if refresh_status != "-":
                    headers.append((b"x-provider-refresh", refresh_status.encode("ascii")))
                message = {**message, "headers": headers}
            await send(message)

        try:
            await self.app(scope, receive, send_with_metadata)
        except Exception as exc:
            elapsed_ms = (_time.perf_counter() - start) * 1000
            logger.error(
                "%s %s -> ERR %.1fms ip=%s rid=%s: %s",
                method,
                path,
                elapsed_ms,
                client_ip,
                request_id,
                exc,
                exc_info=True,
            )
            raise
        elapsed_ms = (_time.perf_counter() - start) * 1000
        is_health = _is_health_path(path)
        if is_health and not logger.isEnabledFor(logging.DEBUG):
            return
        device_id = "-"
        for header_name, header_val in scope.get("headers", ()):
            if header_name == b"x-device-id":
                device_id = header_val.decode("latin-1")
                break
        line = "%s %s -> %s %.1fms ip=%s device=%s rid=%s"
        args = (
            method,
            path,
            status_code,
            elapsed_ms,
            client_ip,
            device_id,
            request_id,
        )
        if is_health:
            logger.debug(line, *args)
        else:
            logger.info(
                line + " cache=%s refresh=%s",
                *args,
                get_cache_status(),
                get_refresh_status(),
            )


__all__ = ["RequestLoggingMiddleware", "get_request_id", "set_request_id"]
