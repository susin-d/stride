"""Workspace and Eve endpoints against the real database."""

import pytest

from tests.support.auth import headers_for
from tests.support.db import seed_user

STRANGER = headers_for({"uid": "stranger", "email": "s@example.com", "name": "S"})
HACKATHON = {
    "title": "Build Week", "organizer": "Acme", "starts_at": "2099-01-01T09:00:00Z", "ends_at": "2099-01-02T09:00:00Z",
    "mode": "In person", "team_size": "2-4", "tags": ["ai"], "url": "https://example.com/build",
}
RECORDS = {
    "jobs": ({"company": "Acme", "role": "Engineer"}, {"status": "Interview"}),
    "projects": ({"name": "Stride Web", "lifecycle_phase": "design"}, {"lifecycle_phase": "build"}),
    "hackathons": (HACKATHON, {"mode": "Online", "url": "https://example.com/new"}),
}


@pytest.fixture(autouse=True)
def signed_in_user(db):
    seed_user()


def test_health_hides_the_endpoint_list(client):
    body = client.get("/api/v1/health").json()
    assert body["status"] == "ok"
    assert "database" in body["checks"]
    assert body["endpoint_count"] is None


@pytest.mark.parametrize("name", RECORDS)
def test_records_can_be_added_changed_deleted_and_restored(auth_client, name):
    values, change = RECORDS[name]
    base = f"/api/v1/{name}"
    created = auth_client.post(base, json=values)
    assert created.status_code == 201
    url = f"{base}/{created.json()['id']}"
    changed = auth_client.patch(url, json=change).json()
    assert {key: changed[key] for key in change} == change
    kept = {key: value for key, value in values.items() if key not in change and not key.endswith("_at")}
    assert {key: changed[key] for key in kept} == kept

    assert auth_client.delete(url).status_code == 204
    assert auth_client.get(base).json()["items"] == []
    assert auth_client.post(f"{url}/restore").status_code == 200
    assert [item["id"] for item in auth_client.get(base).json()["items"]] == [created.json()["id"]]


@pytest.mark.parametrize("name", RECORDS)
def test_other_users_cannot_touch_a_record(auth_client, name):
    values, change = RECORDS[name]
    url = f"/api/v1/{name}/{auth_client.post(f'/api/v1/{name}', json=values).json()['id']}"
    assert auth_client.patch(url, json=change, headers=STRANGER).status_code == 404
    assert auth_client.delete(url, headers=STRANGER).status_code == 404
    assert len(auth_client.get(f"/api/v1/{name}").json()["items"]) == 1


def test_a_project_board_made_in_the_browser_keeps_its_id(auth_client):
    response = auth_client.patch("/api/v1/projects/board-7", json={"lifecycle_phase": "build", "status": "Active"})
    assert (response.json()["id"], response.json()["lifecycle_phase"]) == ("board-7", "build")


def test_eve_sessions(auth_client):
    planned = auth_client.post(
        "/api/v1/eve/sessions", json={"messages": [{"role": "user", "content": "Plan my week"}]}
    ).json()["session"]
    empty = auth_client.post("/api/v1/eve/sessions", json={"messages": []}).json()["session"]
    assert (planned["title"], empty["title"], empty["messages"][0]["role"]) == (
        "Plan my week", "New chat", "assistant"
    )
    listed = {row["id"]: row for row in auth_client.get("/api/v1/eve/sessions").json()["sessions"]}
    assert listed.keys() == {planned["id"], empty["id"]}
    assert listed[planned["id"]]["preview"] == "Plan my week"

    url = f"/api/v1/eve/sessions/{planned['id']}"
    assert auth_client.get(url, headers=STRANGER).status_code == 404
    assert auth_client.get(url).json()["session"]["id"] == planned["id"]
    assert [auth_client.delete(url).status_code for _ in range(2)] == [204, 404]
    assert auth_client.get(url).status_code == 404


def test_eve_memories(auth_client):
    memory = auth_client.post("/api/v1/eve/memories", json={"content": "Works on Stride"}).json()["memories"][0]
    assert memory["content"] == "Works on Stride"
    assert len(auth_client.get("/api/v1/eve/memories").json()["memories"]) == 1
    url = f"/api/v1/eve/memories/{memory['id']}"
    assert [auth_client.delete(url).status_code for _ in range(2)] == [200, 404]
