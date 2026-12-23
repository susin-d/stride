"""The shared secret between the server and the WhatsApp worker, in both directions."""

import hashlib
import hmac
from dataclasses import replace

import httpx
import pytest

from app.api.routes.whatsapp import webhook
from app.services.whatsapp import worker_client

SECRET = "test-secret"


@pytest.mark.parametrize(("secret", "expected"), [(SECRET, f"Bearer {SECRET}"), (None, None)])
async def test_requests_to_the_worker_carry_the_secret(monkeypatch, secret, expected):
    seen = []

    def answer(request):
        seen.append(request.headers.get("authorization"))
        return httpx.Response(200, json={"connected": True})

    monkeypatch.setattr(worker_client, "settings", replace(worker_client.settings, whatsapp_worker_secret=secret))
    async with httpx.AsyncClient(transport=httpx.MockTransport(answer)) as client:
        monkeypatch.setattr(worker_client, "get_shared_async_client", lambda: client)
        await worker_client.fetch_status("user-1")
    assert seen == [expected]


def test_only_signed_webhooks_are_accepted(client, monkeypatch):
    monkeypatch.setattr(webhook, "settings", replace(webhook.settings, whatsapp_worker_secret=SECRET))
    body = b'{"type": "message"}'
    signature = hmac.new(SECRET.encode(), body, hashlib.sha256).hexdigest()

    def status(headers):
        return client.post("/api/v1/whatsapp/webhook", content=body, headers=headers).status_code

    assert status({}) == 401
    assert status({"X-Worker-Signature": "0" * 64}) == 401
    assert status({"X-Worker-Signature": signature}) == 200
