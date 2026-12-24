"""The proxy of the headless browser connects to the address it has checked, and only to public ones."""

import http.server
import socket
import threading
from urllib.parse import urlsplit

import httpx
import pytest

from app.core import public_proxy


@pytest.fixture()
def proxy():
    return public_proxy.start_public_proxy()


@pytest.fixture()
def site():
    """A web server that answers with the path and the headers it got."""

    class Site(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            body = f"{self.path} {self.headers['Host']} {self.headers['Connection']}".encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server.server_address[1]
    server.shutdown()
    server.server_close()


def _connect_answer(proxy: str, target: str) -> bytes:
    address = urlsplit(proxy)
    with socket.create_connection((address.hostname, address.port), timeout=5) as client:
        client.sendall(f"CONNECT {target} HTTP/1.1\r\nHost: {target}\r\n\r\n".encode())
        return client.recv(1000).split(b"\r\n")[0]


@pytest.mark.parametrize("host", ["127.0.0.1", "localhost", "169.254.169.254", "10.0.0.1", "[::1]"])
def test_private_addresses_are_refused(proxy, host):
    with httpx.Client(proxy=proxy, trust_env=False) as client:
        assert client.get(f"http://{host}:8000/").status_code == 403
    assert b"403" in _connect_answer(proxy, f"{host}:443")


def test_a_name_is_looked_up_once_and_that_address_is_used(proxy, site, monkeypatch):
    """A second lookup is what an attacker could answer differently."""
    lookups = []
    monkeypatch.setattr(public_proxy, "resolve_public_address", lambda host: lookups.append(host) or "127.0.0.1")
    with httpx.Client(proxy=proxy, trust_env=False) as client:
        answer = client.get(f"http://rebind.test:{site}/page?x=1")
    assert answer.text == f"/page?x=1 rebind.test:{site} close"
    assert lookups == ["rebind.test"]


def test_a_tunnel_passes_bytes_both_ways(proxy, site, monkeypatch):
    monkeypatch.setattr(public_proxy, "resolve_public_address", lambda host: "127.0.0.1")
    address = urlsplit(proxy)
    with socket.create_connection((address.hostname, address.port), timeout=5) as client:
        client.sendall(f"CONNECT secure.test:{site} HTTP/1.1\r\n\r\n".encode())
        assert b"200" in client.recv(1000)
        client.sendall(b"GET /in HTTP/1.0\r\nHost: secure.test\r\n\r\n")
        received = b"".join(iter(lambda: client.recv(1000), b""))
    assert b"/in secure.test" in received


def test_an_unreadable_request_is_refused(proxy):
    address = urlsplit(proxy)
    with socket.create_connection((address.hostname, address.port), timeout=5) as client:
        client.sendall(b"nonsense\r\n\r\n")
        assert b"403" in client.recv(1000)
