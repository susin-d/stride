"""Every field below is saved, read back in a new request, and can be changed and cleared."""

import pytest

from app.core.cache import cache_clear

CONTACT = ("/api/v1/contacts", {"name": "Ada Lovelace"})
JOB = ("/api/v1/jobs", {"company": "Acme Corp", "role": "Engineer"})
PROJECT = ("/api/v1/projects", {"name": "Stride"})

# resource, field, first value, changed value, value when left out
FIELDS = [
    (CONTACT, "category", "work", "client", "general"),
    (CONTACT, "avatar_url", "https://example.com/a.png", "https://example.com/b.png", None),
    (CONTACT, "starred", True, False, False),
    (JOB, "interview_date", "2027-01-10", "2027-01-12", None),
    (JOB, "deadline", "2027-01-05", "2027-01-06", None),
    (PROJECT, "github_url", "https://github.com/a/b", "https://github.com/a/c", ""),
    (PROJECT, "live_url", "https://a.example.com", "https://b.example.com", ""),
]
each_field = pytest.mark.parametrize(
    "resource, field, first, changed, default", FIELDS, ids=[f"{r[0].rsplit('/', 1)[1]}-{f}" for r, f, *_ in FIELDS]
)


def _stored(client, path, row_id):
    """The row as its own page and as the list show it, read from the database."""
    cache_clear()
    single = client.get(f"{path}/{row_id}").json()
    listed = client.get(path).json()
    rows = listed if isinstance(listed, list) else listed["items"]
    return single, next(row for row in rows if row["id"] == row_id)


@each_field
def test_field_is_saved_and_updated(auth_client, resource, field, first, changed, default):
    path, required = resource
    created = auth_client.post(path, json={**required, field: first})
    assert created.status_code == 201
    assert created.json()[field] == first
    row_id = created.json()["id"]
    assert [row[field] for row in _stored(auth_client, path, row_id)] == [first, first]

    updated = auth_client.patch(f"{path}/{row_id}", json={field: changed})
    assert updated.status_code == 200
    assert updated.json()[field] == changed
    assert [row[field] for row in _stored(auth_client, path, row_id)] == [changed, changed]


@each_field
def test_field_left_out_gets_its_default(auth_client, resource, field, first, changed, default):
    path, required = resource
    created = auth_client.post(path, json=required).json()
    assert created[field] == default
    assert [row[field] for row in _stored(auth_client, path, created["id"])] == [default, default]


@each_field
def test_changing_another_field_keeps_the_value(auth_client, resource, field, first, changed, default):
    path, required = resource
    row_id = auth_client.post(path, json={**required, field: first}).json()["id"]
    assert auth_client.patch(f"{path}/{row_id}", json=required).status_code == 200
    assert _stored(auth_client, path, row_id)[0][field] == first


@pytest.mark.parametrize(
    "resource, field, value, cleared",
    [(r, f, first, default) for r, f, first, _, default in FIELDS if f not in ("category", "starred")],
)
def test_optional_field_can_be_cleared(auth_client, resource, field, value, cleared):
    path, required = resource
    row_id = auth_client.post(path, json={**required, field: value}).json()["id"]
    assert auth_client.patch(f"{path}/{row_id}", json={field: None}).status_code == 200
    assert _stored(auth_client, path, row_id)[0][field] == cleared
