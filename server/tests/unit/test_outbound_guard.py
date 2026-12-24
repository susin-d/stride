"""Addresses inside the server's network cannot be reached, and downloads have a size limit."""

import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from app.core import public_http
from app.core.public_http import HttpRequestError, create_async_public_client, create_public_client
from app.services import source_files
from app.services.http_requests import perform_request

real_resolve = public_http.resolve_public_address


@pytest.fixture()
def server(monkeypatch):
    """A real server that is reachable as public.example; every other name is checked as usual."""
    visited = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            visited.append(self.path)
            self.send_response(302 if self.path.startswith("/redirect") else 200)
            if self.path == "/redirect-inside":
                self.send_header("location", f"http://127.0.0.1:{port}/secret")
            if self.path == "/redirect-relative":
                self.send_header("location", "/plain")
            if self.path == "/claims-huge":
                self.send_header("content-length", "999999999")
            self.end_headers()
            if self.path == "/is-huge":  # does not say how large it is
                try:
                    for _ in range(40):
                        self.wfile.write(b"x" * 1_000_000)
                except OSError:
                    pass
            elif not self.path.startswith("/redirect"):
                self.wfile.write(b"hello")

        def log_message(self, *_):
            pass

    http_server = HTTPServer(("127.0.0.1", 0), Handler)
    port = http_server.server_port
    threading.Thread(target=http_server.serve_forever, daemon=True).start()
    monkeypatch.setattr(
        public_http,
        "resolve_public_address",
        lambda host: "127.0.0.1" if host == "public.example" else real_resolve(host),
    )
    monkeypatch.setattr("app.services.http_requests.resolve_public_address", public_http.resolve_public_address)
    yield f"http://public.example:{port}", visited
    http_server.shutdown()
    http_server.server_close()


def test_a_public_address_works(server):
    url, _ = server
    with create_public_client() as client:
        assert client.get(f"{url}/plain").text == "hello"


async def test_the_async_client_has_the_same_guards(server):
    url, visited = server
    async with create_async_public_client() as client:
        assert (await client.get(f"{url}/plain")).text == "hello"
        for path in ("/redirect-inside", "/claims-huge", "/is-huge"):
            with pytest.raises(HttpRequestError):
                await client.get(url + path)
    assert "/secret" not in visited


@pytest.mark.parametrize("path", ["/redirect-inside", "/claims-huge", "/is-huge"])
def test_what_is_refused(server, path):
    url, visited = server
    with create_public_client() as client, pytest.raises(HttpRequestError):
        client.get(url + path)
    assert "/secret" not in visited


def test_a_source_file_cannot_redirect_inside(server):
    url, visited = server
    with pytest.raises(source_files.SourceFileError):
        source_files.fetch_source_bytes("user-1", f"{url}/redirect-inside")
    assert "/secret" not in visited


def test_a_relative_redirect_is_reported_and_not_an_error(server):
    url, _ = server
    assert perform_request("GET", f"{url}/redirect-relative")["status_code"] == 302


@pytest.mark.parametrize(
    "address",
    ["127.0.0.1", "10.0.0.1", "169.254.169.254", "100.64.0.1", "0.0.0.0", "::1", "fd00::1", "::ffff:127.0.0.1", "224.0.0.1"],
)
def test_addresses_that_are_not_public(monkeypatch, address):
    monkeypatch.setattr(public_http.socket, "getaddrinfo", lambda *_: [(0, 0, 0, "", (address, 0))])
    with pytest.raises(HttpRequestError):
        real_resolve("rebind.example")


def test_one_private_address_among_several_is_enough(monkeypatch):
    found = [(0, 0, 0, "", (address, 0)) for address in ("93.184.216.34", "10.0.0.1")]
    monkeypatch.setattr(public_http.socket, "getaddrinfo", lambda *_: found)
    with pytest.raises(HttpRequestError):
        real_resolve("both.example")
