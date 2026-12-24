"""Linked Google and GitHub accounts are stored in the database, with their tokens encrypted."""

from dataclasses import replace
from unittest.mock import AsyncMock

import httpx
import pytest
from sqlalchemy import create_engine, text

from app.api.routes import gmail, google_calendar, google_chat, google_contacts
from app.api.routes.studio.git import _get_github_token
from app.db import SqlClient, sync_engine
from app.repositories import contacts
from app.repositories.integration_accounts import IntegrationAccounts
from app.repositories.settings import load_integration, save_integration
from app.services.intake import sources_scan
from app.services.oauth import google as google_oauth
from tests.support.auth import TEST_USER
from tests.support.db import get_sql_client, seed_user

ME = TEST_USER["uid"]


@pytest.fixture()
def linked(auth_client, monkeypatch):
    """A signed-in client, with keys to encrypt tokens."""
    seed_user()
    keys = {f"google_oauth_{name}": name for name in ("client_id", "client_secret", "state_secret")}
    monkeypatch.setattr(google_oauth, "settings", replace(google_oauth.settings, **keys))
    monkeypatch.setattr(google_calendar, "_calendar_cache", {})
    return auth_client


def _restarted() -> SqlClient:
    """What a new server process has: a client of its own, on the same database."""
    return SqlClient(create_engine(sync_engine.url))


def _accounts(provider, database=None) -> IntegrationAccounts:
    return IntegrationAccounts(database or get_sql_client(), ME, provider)


def _encrypted(token):
    return google_oauth.encrypt_google_token(token)


def _expired(*_args, **_kwargs):
    request = httpx.Request("GET", "https://example.com")
    raise httpx.HTTPStatusError("expired", request=request, response=httpx.Response(401, request=request))


def test_accounts_survive_a_restart(linked):
    _accounts("gmail").save("one", {"email": "me@example.com", "access_token": "t1"})
    _accounts("gmail").save("two", {"email": "me2@example.com"})

    after = _accounts("gmail", _restarted())
    assert [account["id"] for account in after.list()] == ["one", "two"]
    assert after.get_or_first()["id"] == "one"
    assert after.update("one", {"access_token": "t2"}) and not after.update("gone", {"access_token": "t"})
    assert after.delete("two")

    later = _accounts("gmail", _restarted())
    assert later.list() == [{"id": "one", "email": "me@example.com", "access_token": "t2"}]
    assert _accounts("google_chat", _restarted()).list() == []
    assert IntegrationAccounts(_restarted(), "stranger", "gmail").get("one") is None


def test_single_account_integrations_survive_a_restart(linked):
    save_integration(get_sql_client(), ME, "google_drive", {"refresh_token": "r"})
    assert load_integration(_restarted(), ME, "google_drive")["refresh_token"] == "r"


def test_gmail_saves_a_refreshed_token(linked, monkeypatch):
    _accounts("gmail").save("a", {"access_token": _encrypted("old"), "refresh_token": _encrypted("r")})
    monkeypatch.setattr(gmail, "refresh_google_token", AsyncMock(return_value="new"))

    async def labels(token):
        return [] if token == "new" else _expired()

    monkeypatch.setattr(gmail, "fetch_gmail_labels", labels)
    assert linked.get("/api/v1/integrations/gmail/labels").status_code == 200
    saved = _accounts("gmail", _restarted()).get("a")["access_token"]
    assert google_oauth.decrypt_google_token(saved) == "new"


@pytest.mark.parametrize("path, provider", [("gmail", "gmail"), ("google-contacts", "google_contacts")])
def test_disconnecting_removes_one_account_or_all(linked, path, provider):
    for account_id in ("a", "b", "c"):
        _accounts(provider).save(account_id, {"email": account_id})
    url = f"/api/v1/integrations/{path}"
    linked.post(f"{url}/disconnect?account_id=a")
    assert [account["id"] for account in linked.get(f"{url}/accounts").json()["accounts"]] == ["b", "c"]
    linked.post(f"{url}/disconnect")
    assert _accounts(provider, _restarted()).list() == []


def test_calendar_saves_the_list_of_calendars(linked, monkeypatch):
    _accounts("google_calendar").save("a", {"email": "me@example.com", "refresh_token": _encrypted("r")})
    data = {"calendars": [{"id": "work"}], "events": [{"id": "e"}]}
    monkeypatch.setattr(google_calendar, "refresh_google_token", AsyncMock(return_value="t"))
    monkeypatch.setattr(google_calendar, "google_calendar_data", AsyncMock(return_value=data))
    shown = linked.get("/api/v1/integrations/google-calendar/data?force_refresh=true").json()
    assert ([c["id"] for c in shown["connections"]], [e["id"] for e in shown["events"]]) == (["a"], ["a:e"])
    assert _accounts("google_calendar", _restarted()).get("a")["calendars"] == data["calendars"]
    assert linked.delete("/api/v1/integrations/google-calendar/accounts/a").status_code == 204
    assert _accounts("google_calendar").list() == []


def test_contacts_are_imported_once(linked, monkeypatch):
    _accounts("google_contacts").save("a", {"access_token": _encrypted("t")})
    people = [{"name": "Ann", "email": "ann@example.com"}, {"name": "Bob", "phone": "+1 555"}]
    monkeypatch.setattr(google_contacts, "fetch_google_people_connections", AsyncMock(return_value=people))
    url = "/api/v1/integrations/google-contacts/import"
    assert [linked.post(url).json()["imported_count"] for _ in range(2)] == [2, 0]
    assert [contact.name for contact in contacts.list_contacts(get_sql_client(), ME)] == ["Ann", "Bob"]


def test_chat_tokens_are_encrypted_in_the_database(linked, monkeypatch):
    class Google:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            return None

        async def get(self, url, **_):
            return httpx.Response(200, json={"email": "me@example.com"}, request=httpx.Request("GET", url))

    monkeypatch.setattr(google_chat, "create_async_client", lambda **_: Google())
    url = "/api/v1/integrations/google-chat/accounts"
    account = linked.post(url, json={"access_token": "plain-secret"}).json()["account"]
    with sync_engine.connect() as connection:
        stored = str(connection.execute(text("SELECT data FROM integration_accounts")).all())
    assert "me@example.com" in stored and "plain-secret" not in stored
    assert [item["id"] for item in linked.get(url).json()["accounts"]] == [account["id"]]
    assert "token" not in linked.get(url).text
    assert [linked.delete(f"{url}/{account['id']}").status_code for _ in range(2)] == [200, 404]


@pytest.mark.anyio
async def test_a_stored_chat_token_can_be_used(linked):
    assert await google_chat.resolve_chat_access_token({"access_token": _encrypted("plain")}) == "plain"
    assert await google_chat.resolve_chat_access_token({}) is None


@pytest.mark.anyio
async def test_scanning_without_accounts_finds_nothing(linked):
    assert await sources_scan.scan_gmail_for_intake(get_sql_client(), ME) == []
    assert await sources_scan.scan_google_chat_for_intake(get_sql_client(), ME) == []


def test_drive_opens_a_linked_document(linked, monkeypatch):
    document = {"name": "Notes", "modified_at": "2026-01-01T00:00:00Z", "url": "", "drive_file_id": None}
    linked.put("/api/v1/documents/d", json=document)
    url = "/api/v1/integrations/google-drive/editor-url"
    assert [linked.get(f"{url}/{name}").status_code for name in ("missing", "d")] == [404, 409]
    linked.put("/api/v1/documents/d", json={**document, "drive_file_id": "f"})
    assert "Connect Google Drive" in linked.get(f"{url}/d").json()["detail"]


def test_the_studio_finds_the_github_token(linked, monkeypatch):
    monkeypatch.setattr("app.services.oauth.decrypt_token", lambda value: value.removeprefix("enc:"))
    assert _get_github_token(get_sql_client(), ME) is None
    save_integration(get_sql_client(), ME, "github", {"access_token": "enc:token"})
    assert _get_github_token(get_sql_client(), ME) == "token"
