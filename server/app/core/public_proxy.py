"""A web proxy on this computer that only connects to the public internet.

The headless browser looks names up by itself, after any check we make. A name could point to a public
address during the check and to the server's own network right after it. Behind this proxy the browser
looks up nothing: the proxy does it once, and connects to the very address it has checked.
"""

import logging
import select
import socket
import socketserver
import threading
from urllib.parse import urlsplit

from app.core.public_http import HttpRequestError, resolve_public_address

logger = logging.getLogger(__name__)

_CONNECT_TIMEOUT_S = 10
_IDLE_TIMEOUT_S = 120
_MAX_HEAD_BYTES = 64 * 1024
_CHUNK_BYTES = 64 * 1024
_HOP_HEADERS = (b"proxy-connection:", b"proxy-authorization:", b"connection:", b"keep-alive:")


def _connect(host: str | None, port: int) -> socket.socket:
    if not host:
        raise HttpRequestError("The request names no host.")
    return socket.create_connection((resolve_public_address(host), port), timeout=_CONNECT_TIMEOUT_S)


def _read_head(client: socket.socket) -> tuple[bytes, bytes]:
    """The request line with the headers, and what has already arrived after them."""
    data = b""
    while b"\r\n\r\n" not in data:
        chunk = client.recv(_CHUNK_BYTES)
        if not chunk or len(data) > _MAX_HEAD_BYTES:
            return b"", b""
        data += chunk
    head, _, rest = data.partition(b"\r\n\r\n")
    return head, rest


def _relay(client: socket.socket, server: socket.socket) -> None:
    """Pass bytes on in both directions until one side ends or both are quiet for a while."""
    other = {client: server, server: client}
    while True:
        readable, _, _ = select.select([client, server], [], [], _IDLE_TIMEOUT_S)
        if not readable:
            return
        for source in readable:
            chunk = source.recv(_CHUNK_BYTES)
            if not chunk:
                return
            other[source].sendall(chunk)


class _ProxyHandler(socketserver.BaseRequestHandler):
    def handle(self) -> None:
        self.request.settimeout(_IDLE_TIMEOUT_S)
        try:
            head, rest = _read_head(self.request)
            if head:
                self._forward(head, rest)
        except (HttpRequestError, ValueError) as error:
            logger.info("Refused a request of the headless browser: %s", error)
            self._refuse(b"403 Forbidden")
        except OSError as error:
            logger.info("A connection of the headless browser failed: %s", error)
            self._refuse(b"502 Bad Gateway")

    def _forward(self, head: bytes, rest: bytes) -> None:
        request_line, *headers = head.split(b"\r\n")
        method, target, version = request_line.split(b" ")
        if method == b"CONNECT":  # https and web sockets
            address = urlsplit(f"//{target.decode('ascii')}")
            with _connect(address.hostname, address.port or 443) as server:
                self.request.sendall(b"HTTP/1.1 200 Connection established\r\n\r\n")
                server.sendall(rest)
                _relay(self.request, server)
            return
        address = urlsplit(target.decode("ascii"))
        if address.scheme != "http":
            raise HttpRequestError("Only http and https addresses are allowed.")
        path = f"{address.path or '/'}{f'?{address.query}' if address.query else ''}".encode("ascii")
        kept = [header for header in headers if not header.lower().startswith(_HOP_HEADERS)]
        # One request per connection: the next one may be for another host
        lines = [b" ".join((method, path, version)), *kept, b"Connection: close"]
        with _connect(address.hostname, address.port or 80) as server:
            server.sendall(b"\r\n".join(lines) + b"\r\n\r\n" + rest)
            _relay(self.request, server)

    def _refuse(self, status: bytes) -> None:
        try:
            self.request.sendall(b"HTTP/1.1 " + status + b"\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
        except OSError as error:
            logger.debug("The headless browser had already closed the connection: %s", error)


class _ProxyServer(socketserver.ThreadingTCPServer):
    daemon_threads = True


def start_public_proxy() -> str:
    """Start the proxy on a free port of the loopback interface and return its address."""
    server = _ProxyServer(("127.0.0.1", 0), _ProxyHandler)
    threading.Thread(target=server.serve_forever, name="public-proxy", daemon=True).start()
    return f"http://127.0.0.1:{server.server_address[1]}"
