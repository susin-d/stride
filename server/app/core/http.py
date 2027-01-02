"""Reusable HTTP client factory — single source for httpx usage.

Shares keep-alive transport pools across callers so every ``create_async_client``
and ``create_sync_client`` call reuses warm TCP/TLS connections and avoids
per-request transport/SSL initialization (~300ms on Windows) while keeping
per-client cookies, headers, base_url, timeouts, and redirect policies isolated.
"""

import asyncio
import ssl
import threading
from functools import lru_cache

import httpx

DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36 Stride/1.0"
)

DEFAULT_TIMEOUT = httpx.Timeout(10.0, connect=5.0)
DEFAULT_LIMITS = httpx.Limits(max_keepalive_connections=10, max_connections=20)
_SHARED_POOL_LIMITS = httpx.Limits(max_keepalive_connections=20, max_connections=50, keepalive_expiry=30.0)

_shared_async_transport: httpx.AsyncHTTPTransport | None = None
_shared_async_transport_loop: asyncio.AbstractEventLoop | None = None
_shared_async_client: httpx.AsyncClient | None = None
_shared_async_client_loop: asyncio.AbstractEventLoop | None = None

_sync_transport_lock = threading.Lock()
_shared_sync_transport: httpx.HTTPTransport | None = None
_shared_sync_client: httpx.Client | None = None


class _NonClosingAsyncTransport(httpx.AsyncBaseTransport):
    """Forwards requests to a shared keep-alive pool without closing it on client exit."""

    __slots__ = ("_inner",)

    def __init__(self, inner: httpx.AsyncHTTPTransport) -> None:
        self._inner = inner

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        return await self._inner.handle_async_request(request)

    async def aclose(self) -> None:
        return None


class _NonClosingSyncTransport(httpx.BaseTransport):
    """Sync counterpart that preserves the shared keep-alive pool across context exits."""

    __slots__ = ("_inner",)

    def __init__(self, inner: httpx.HTTPTransport) -> None:
        self._inner = inner

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        return self._inner.handle_request(request)

    def close(self) -> None:
        return None


@lru_cache(maxsize=1)
def ssl_context() -> ssl.SSLContext:
    """httpx reads all root certificates again for every client unless it gets a finished context."""
    return httpx.create_ssl_context()


def _get_shared_async_transport() -> httpx.AsyncHTTPTransport | None:
    global _shared_async_transport, _shared_async_transport_loop
    try:
        running_loop = asyncio.get_running_loop()
    except RuntimeError:
        return None
    if _shared_async_transport is None or _shared_async_transport_loop is not running_loop:
        _shared_async_transport = httpx.AsyncHTTPTransport(
            verify=ssl_context(),
            limits=_SHARED_POOL_LIMITS,
        )
        _shared_async_transport_loop = running_loop
    return _shared_async_transport


def _get_shared_sync_transport() -> httpx.HTTPTransport:
    global _shared_sync_transport
    if _shared_sync_transport is None:
        with _sync_transport_lock:
            if _shared_sync_transport is None:
                _shared_sync_transport = httpx.HTTPTransport(
                    verify=ssl_context(),
                    limits=_SHARED_POOL_LIMITS,
                )
    return _shared_sync_transport


def _default_client_kwargs(
    *,
    timeout: float | httpx.Timeout | None,
    base_url: str | None,
    headers: dict[str, str] | None,
    follow_redirects: bool,
    use_transport: bool = False,
) -> dict:
    resolved_timeout = (
        timeout
        if isinstance(timeout, httpx.Timeout)
        else httpx.Timeout(timeout)
        if timeout is not None
        else DEFAULT_TIMEOUT
    )
    resolved_headers = {"User-Agent": DEFAULT_USER_AGENT}
    if headers:
        resolved_headers.update(headers)
    kwargs: dict = {
        "timeout": resolved_timeout,
        "headers": resolved_headers,
        "follow_redirects": follow_redirects,
    }
    if not use_transport:
        kwargs["limits"] = DEFAULT_LIMITS
        kwargs["verify"] = ssl_context()
    if base_url:
        kwargs["base_url"] = base_url
    return kwargs


def create_async_client(
    *,
    timeout: float | httpx.Timeout | None = None,
    base_url: str | None = None,
    headers: dict[str, str] | None = None,
    follow_redirects: bool = True,
) -> httpx.AsyncClient:
    """Create an AsyncClient backed by the shared keep-alive transport pool."""
    shared = _get_shared_async_transport()
    if shared is not None:
        return httpx.AsyncClient(
            transport=_NonClosingAsyncTransport(shared),
            **_default_client_kwargs(
                timeout=timeout,
                base_url=base_url,
                headers=headers,
                follow_redirects=follow_redirects,
                use_transport=True,
            ),
        )
    return httpx.AsyncClient(
        **_default_client_kwargs(timeout=timeout, base_url=base_url, headers=headers, follow_redirects=follow_redirects)
    )


def get_shared_async_client() -> httpx.AsyncClient:
    """Return the process-wide keepalive AsyncClient for the running event loop."""
    global _shared_async_client, _shared_async_client_loop
    running_loop = asyncio.get_running_loop()
    if _shared_async_client is None or _shared_async_client_loop is not running_loop:
        shared = _get_shared_async_transport()
        _shared_async_client = httpx.AsyncClient(
            transport=_NonClosingAsyncTransport(shared) if shared is not None else None,
            **_default_client_kwargs(
                timeout=None,
                base_url=None,
                headers=None,
                follow_redirects=True,
                use_transport=shared is not None,
            ),
        )
        _shared_async_client_loop = running_loop
    return _shared_async_client


def create_sync_client(
    *,
    timeout: float | httpx.Timeout | None = None,
    base_url: str | None = None,
    headers: dict[str, str] | None = None,
    follow_redirects: bool = True,
) -> httpx.Client:
    """Sync counterpart backed by the shared keep-alive transport pool."""
    return httpx.Client(
        transport=_NonClosingSyncTransport(_get_shared_sync_transport()),
        **_default_client_kwargs(
            timeout=timeout,
            base_url=base_url,
            headers=headers,
            follow_redirects=follow_redirects,
            use_transport=True,
        ),
    )


def get_shared_sync_client() -> httpx.Client:
    """Return the process-wide thread-safe keep-alive sync Client."""
    global _shared_sync_client
    if _shared_sync_client is None:
        with _sync_transport_lock:
            if _shared_sync_client is None:
                _shared_sync_client = create_sync_client()
    return _shared_sync_client


async def close_shared_http_clients() -> None:
    """Close shared keep-alive HTTP transport pools cleanly on app shutdown."""
    global _shared_async_client, _shared_async_client_loop
    global _shared_async_transport, _shared_async_transport_loop
    global _shared_sync_client, _shared_sync_transport

    if _shared_async_client is not None:
        try:
            await _shared_async_client.aclose()
        except Exception:
            pass
        _shared_async_client = None
        _shared_async_client_loop = None

    if _shared_async_transport is not None:
        try:
            await _shared_async_transport.aclose()
        except Exception:
            pass
        _shared_async_transport = None
        _shared_async_transport_loop = None

    with _sync_transport_lock:
        if _shared_sync_client is not None:
            try:
                _shared_sync_client.close()
            except Exception:
                pass
            _shared_sync_client = None
        if _shared_sync_transport is not None:
            try:
                _shared_sync_transport.close()
            except Exception:
                pass
            _shared_sync_transport = None
