"""API tests: Gmail OAuth integration routes under /api/v1/integrations/gmail/*."""

from dataclasses import replace
from unittest.mock import AsyncMock, patch


class TestGmailAuthAndAccounts:
    def test_accounts_requires_auth(self, client, db):
        assert client.get("/api/v1/integrations/gmail/accounts").status_code == 401

    def test_accounts_empty_by_default(self, auth_client, db):
        res = auth_client.get("/api/v1/integrations/gmail/accounts")
        assert res.status_code == 200
        assert res.json() == {"accounts": []}

    def test_authorize_returns_url_when_configured(self, auth_client, db, monkeypatch):
        from app.api.routes import gmail as gmail_route
        from app.services.oauth import google as google_oauth

        patched_settings = replace(
            gmail_route.settings,
            google_oauth_client_id="client-id",
            google_oauth_client_secret="client-secret",
            google_oauth_state_secret="state-secret",
            google_gmail_oauth_callback_url="http://127.0.0.1:8000/api/v1/integrations/gmail/callback",
        )
        monkeypatch.setattr(gmail_route, "settings", patched_settings)
        monkeypatch.setattr(google_oauth, "settings", patched_settings)

        res = auth_client.get("/api/v1/integrations/gmail/authorize")
        assert res.status_code == 200
        url = res.json()["url"]
        assert "accounts.google.com/o/oauth2/v2/auth" in url
        assert "gmail.modify" in url

    def test_disconnect_succeeds_when_empty(self, auth_client, db):
        res = auth_client.post("/api/v1/integrations/gmail/disconnect")
        assert res.status_code == 200
        assert res.json() == {"status": "disconnected"}


class TestGmailMessagesAndActions:
    def test_untrash_requires_auth(self, client, db):
        res = client.post("/api/v1/integrations/gmail/messages/msg-1/untrash?account_id=acc-1")
        assert res.status_code == 401

    def test_messages_requires_connected_account(self, auth_client, db):
        res = auth_client.get("/api/v1/integrations/gmail/messages")
        assert res.status_code == 400

    def test_messages_and_actions_with_connected_account(self, auth_client, db, monkeypatch):
        from app.api.routes import gmail as gmail_route
        from app.db import get_firestore
        from app.services.oauth import google as google_oauth

        patched_settings = replace(
            gmail_route.settings,
            google_oauth_client_id="client-id",
            google_oauth_client_secret="client-secret",
            google_oauth_state_secret="state-secret",
        )
        monkeypatch.setattr(gmail_route, "settings", patched_settings)
        monkeypatch.setattr(google_oauth, "settings", patched_settings)

        # Seed an encrypted Gmail account for the test user
        uid = auth_client.get("/api/v1/auth/me").json()["uid"]
        enc_token = google_oauth.encrypt_google_token("fake-access-token")
        gmail_route._accounts_collection(get_firestore(), uid).document("acc-1").set(
            {
                "email": "me@gmail.com",
                "name": "Me",
                "access_token": enc_token,
            }
        )

        assert len(auth_client.get("/api/v1/integrations/gmail/accounts").json()["accounts"]) == 1

        mock_list = {
            "messages": [
                {
                    "id": "msg-1",
                    "threadId": "thr-1",
                    "snippet": "Hello world",
                    "labelIds": ["INBOX", "UNREAD"],
                    "from": "Alice <alice@example.com>",
                    "to": "me@gmail.com",
                    "subject": "Project sync",
                    "date": "Mon, 29 Nov 2026 10:00:00 +0000",
                    "internalDate": "1795946400000",
                    "isUnread": True,
                    "isStarred": False,
                }
            ],
            "nextPageToken": None,
            "resultSizeEstimate": 1,
        }

        with patch("app.api.routes.gmail.fetch_gmail_messages", new=AsyncMock(return_value=mock_list)):
            res = auth_client.get("/api/v1/integrations/gmail/messages")
            assert res.status_code == 200
            body = res.json()
            assert len(body["messages"]) == 1
            assert body["messages"][0]["id"] == "msg-1"
            assert body["messages"][0]["subject"] == "Project sync"

        with patch("app.api.routes.gmail.send_gmail_message", new=AsyncMock(return_value={"id": "sent-1"})):
            res = auth_client.post(
                "/api/v1/integrations/gmail/send",
                json={"to": "alice@example.com", "subject": "Re: Project sync", "body": "Sounds good"},
            )
            assert res.status_code == 200
            assert res.json()["id"] == "sent-1"

        restored = {**mock_list["messages"][0], "labelIds": ["INBOX"]}
        with patch("app.api.routes.gmail.untrash_gmail_message", new=AsyncMock(return_value=restored)) as untrash:
            res = auth_client.post("/api/v1/integrations/gmail/messages/msg-1/untrash?account_id=acc-1")
            assert res.status_code == 200
            assert res.json()["labelIds"] == ["INBOX"]
            untrash.assert_awaited_once_with("fake-access-token", "msg-1")

            res = auth_client.post("/api/v1/integrations/gmail/messages/msg-1/untrash?account_id=other")
            assert res.status_code == 400
            untrash.assert_awaited_once()

    def test_schedule_todo_and_eve_from_gmail(self, auth_client, db):
        todo_res = auth_client.post(
            "/api/v1/integrations/gmail/schedule-todo",
            json={
                "gmail_message_id": "msg-1",
                "subject": "Submit proposal",
                "snippet": "Please submit by Friday",
                "due_date": "2026-12-04",
                "target": "calendar",
            },
        )
        assert todo_res.status_code == 200
        assert todo_res.json()["todo"]["title"] == "Submit proposal"
        assert todo_res.json()["gmail_message_id"] == "msg-1"

        eve_res = auth_client.post(
            "/api/v1/integrations/gmail/schedule-eve",
            json={
                "gmail_message_id": "msg-1",
                "subject": "Submit proposal",
                "snippet": "Please submit by Friday",
                "sender": "boss@example.com",
            },
        )
        assert eve_res.status_code == 200
        assert eve_res.json()["schedule"]["title"] == "Submit proposal"
        assert eve_res.json()["gmail_message_id"] == "msg-1"
