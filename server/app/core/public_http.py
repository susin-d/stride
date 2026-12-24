"""HTTP clients for addresses that users or web pages choose.

They only connect to addresses on the public internet and stop at a size limit. The address is checked at
the moment of connecting, and that same address is used: a name could otherwise point to a public address
during a check and to the server's own network right after it.
"""

import ipaddress
import socket
from collections.abc import AsyncIterator, Iterator

import anyio
import httpcore
import httpx

from app.core.http import DEFAULT_LIMITS, DEFAULT_TIMEOUT, DEFAULT_USER_AGENT, ssl_context

MAX_DOWNLOAD_BYTES = 10 * 1024 * 1024


class HttpRequestError(ValueError):
    """Raised when a request is blocked or cannot be completed."""


def _is_public(address: str) -> bool:
    ip = ipaddress.ip_address(address.partition("%")[0])
    ip = getattr(ip, "ipv4_mapped", None) or ip
    return ip.is_global and not ip.is_multicast and not ip.is_reserved


def resolve_public_address(host: str) -> str:
    """An address of the host to connect to. Refuses the host if any of its addresses is not public."""
    try:
        addresses = [info[4][0] for info in socket.getaddrinfo(host, None)]
    except (socket.gaierror, UnicodeError) as error:
        raise HttpRequestError(f"Cannot resolve host '{host}'.") from error
    if not addresses or not all(_is_public(address) for address in addresses):
        raise HttpRequestError("Requests to private or reserved addresses are not allowed.")
    return addresses[0]


class _PublicBackend(httpcore.SyncBackend):
    def connect_tcp(self, host, port, timeout=None, local_address=None, socket_options=None):
        return super().connect_tcp(resolve_public_address(host), port, timeout, local_address, socket_options)


class _AsyncPublicBackend(httpcore.AnyIOBackend):
    async def connect_tcp(self, host, port, timeout=None, local_address=None, socket_options=None):
        address = await anyio.to_thread.run_sync(resolve_public_address, host)
        return await super().connect_tcp(address, port, timeout, local_address, socket_options)


def _pool_options() -> dict:
    return {
        "ssl_context": ssl_context(),
        "max_connections": DEFAULT_LIMITS.max_connections,
        "max_keepalive_connections": DEFAULT_LIMITS.max_keepalive_connections,
    }


# httpx has no option for the network backend, so the connection pool is replaced after its own set-up.
class _PublicTransport(httpx.HTTPTransport):
    def __init__(self):
        super().__init__(verify=ssl_context())
        self._pool = httpcore.ConnectionPool(**_pool_options(), network_backend=_PublicBackend())


class _AsyncPublicTransport(httpx.AsyncHTTPTransport):
    def __init__(self):
        super().__init__(verify=ssl_context())
        self._pool = httpcore.AsyncConnectionPool(**_pool_options(), network_backend=_AsyncPublicBackend())


class _SizeLimit:
    def __init__(self) -> None:
        self._received = 0

    def add(self, chunk: bytes) -> None:
        self._received += len(chunk)
        if self._received > MAX_DOWNLOAD_BYTES:
            raise HttpRequestError("The response is too large.")


class _LimitedStream(httpx.SyncByteStream):
    def __init__(self, stream: httpx.SyncByteStream):
        self._stream = stream

    def __iter__(self) -> Iterator[bytes]:
        limit = _SizeLimit()
        for chunk in self._stream:
            limit.add(chunk)
            yield chunk

    def close(self) -> None:
        self._stream.close()


class _AsyncLimitedStream(httpx.AsyncByteStream):
    def __init__(self, stream: httpx.AsyncByteStream):
        self._stream = stream

    async def __aiter__(self) -> AsyncIterator[bytes]:
        limit = _SizeLimit()
        async for chunk in self._stream:
            limit.add(chunk)
            yield chunk

    async def aclose(self) -> None:
        await self._stream.aclose()


def limit_response(response: httpx.Response) -> None:
    """httpx response hook: a file that says it is too large is not downloaded, and any other is cut off."""
    size = response.headers.get("content-length", "")
    if size.isdigit() and int(size) > MAX_DOWNLOAD_BYTES:
        raise HttpRequestError("The response is too large.")
    response.stream = _LimitedStream(response.stream)


async def limit_async_response(response: httpx.Response) -> None:
    size = response.headers.get("content-length", "")
    if size.isdigit() and int(size) > MAX_DOWNLOAD_BYTES:
        raise HttpRequestError("The response is too large.")
    response.stream = _AsyncLimitedStream(response.stream)


def _client_options(timeout: float | httpx.Timeout | None, follow_redirects: bool) -> dict:
    return {
        "timeout": DEFAULT_TIMEOUT if timeout is None else timeout,
        "follow_redirects": follow_redirects,
        # Without compression the limit counts what ends up in memory
        "headers": {"User-Agent": DEFAULT_USER_AGENT, "Accept-Encoding": "identity"},
    }


def create_public_client(
    *, timeout: float | httpx.Timeout | None = None, follow_redirects: bool = True
) -> httpx.Client:
    return httpx.Client(
        **_client_options(timeout, follow_redirects),
        transport=_PublicTransport(),
        event_hooks={"response": [limit_response]},
    )


def create_async_public_client(
    *, timeout: float | httpx.Timeout | None = None, follow_redirects: bool = True
) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        **_client_options(timeout, follow_redirects),
        transport=_AsyncPublicTransport(),
        event_hooks={"response": [limit_async_response]},
    )
