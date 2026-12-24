"""What one user, or nobody in particular, can make the server do."""

import pytest

from app.api.routes import email as email_routes
from app.core.config import settings
from tests.support.auth import override_settings


@pytest.fixture
def outbox(monkeypatch):
    sent = []
    for name in ("send_email", "send_announcement_email", "send_reminder_email"):
        monkeypatch.setattr(email_routes, name, lambda **mail: sent.append(mail) or True)
    return sent


@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("send-test", {}),
        ("send-announcement", {"title": "Hi", "message": "Click here"}),
        ("send-reminder", {"reminder_title": "Pay now"}),
    ],
)
def test_mail_goes_to_the_users_own_address_only(auth_client, db, outbox, path, body):
    refused = auth_client.post(f"/api/v1/email/{path}", json={**body, "to_email": "stranger@example.com"})
    assert refused.status_code == 403
    assert outbox == []
    assert auth_client.post(f"/api/v1/email/{path}", json=body).status_code == 200
    assert len(outbox) == 1


def test_a_mail_error_does_not_show_the_mail_server(auth_client, db, monkeypatch):
    def fail(**_):
        raise email_routes.EmailDeliveryError("smtp.internal refused user mailer")

    monkeypatch.setattr(email_routes, "send_email", fail)
    answer = auth_client.post("/api/v1/email/send-test")
    assert answer.status_code == 502
    assert "smtp.internal" not in answer.text


def test_unsigned_whatsapp_events_are_refused_in_production(client):
    body = {"type": "message", "userId": "user-1", "chatId": "x", "content": "@eve", "isFromMe": True}
    with override_settings(app_env="production", whatsapp_worker_secret=None):
        assert client.post("/api/v1/whatsapp/webhook", json=body).status_code == 503


@pytest.mark.parametrize("secret", ["wrong", "ünïcode"])
def test_a_wrong_cron_secret_is_refused(client, secret):
    assert settings.cron_secret
    assert client.get("/api/v1/cron/process-jobs", params={"secret": secret}).status_code == 401
