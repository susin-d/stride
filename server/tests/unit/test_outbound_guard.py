"""Addresses inside the server's network cannot be reached through a redirect."""

import httpx
import pytest

from app.services import http_requests
from app.services.http_requests import GUARD_HOOKS, HttpRequestError


@pytest.fixture()
def visited(monkeypatch):
    addresses = {"public.example": "93.184.216.34"}
    monkeypatch.setattr(
        http_requests.socket, "getaddrinfo", lambda host, _: [(0, 0, 0, "", (addresses.get(host, host), 0))]
    )
    return []


def _get(visited, answer):
    def handler(request):
        visited.append(request.url.host)
        return answer(request)

    with httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=True, event_hooks=GUARD_HOOKS) as client:
        return client.get("http://public.example/")


def test_redirect_to_a_private_address_is_not_followed(visited):
    with pytest.raises(HttpRequestError):
        _get(visited, lambda _: httpx.Response(302, headers={"location": "http://169.254.169.254/token"}))
    assert visited == ["public.example"]


def test_huge_responses_are_refused(visited):
    size = str(http_requests.MAX_DOWNLOAD_BYTES + 1)
    with pytest.raises(HttpRequestError):
        _get(visited, lambda _: httpx.Response(200, headers={"content-length": size}))
