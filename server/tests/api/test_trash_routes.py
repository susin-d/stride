"""API and purge tests for /api/v1/trash (Trash / Recently Deleted)."""

from datetime import timedelta

from app.db import get_db_client
from app.db.sql.values import utc_now
from app.models import Contact
from app.services.trash import purge_expired_trash


def _create_and_delete_contact(auth_client, name="Ada Lovelace"):
    res = auth_client.post("/api/v1/contacts", json={"name": name, "company": "Stride"})
    assert res.status_code == 201
    contact = res.json()
    assert auth_client.delete(f"/api/v1/contacts/{contact['id']}").status_code == 204
    return contact


def _create_and_delete_todo(auth_client, title="Ship trash UI"):
    res = auth_client.post("/api/v1/todos", json={"title": title, "priority": "high"})
    assert res.status_code == 201
    todo = res.json()
    assert auth_client.delete(f"/api/v1/todos/{todo['id']}").status_code == 204
    return todo


class TestTrashRoutes:
    def test_empty_trash_initially(self, auth_client):
        res = auth_client.get("/api/v1/trash")
        assert res.status_code == 200
        body = res.json()
        assert body["items"] == []
        assert body["counts"] == {}
        assert body["total"] == 0
        assert body["retention_days"] == 30

    def test_lists_deleted_items_with_counts_and_filters(self, auth_client):
        contact = _create_and_delete_contact(auth_client, "Grace Hopper")
        todo = _create_and_delete_todo(auth_client, "Review PR")

        res = auth_client.get("/api/v1/trash")
        assert res.status_code == 200
        body = res.json()
        assert body["total"] == 2
        assert body["counts"] == {"contacts": 1, "todos": 1}
        ids = {(item["kind"], item["id"]) for item in body["items"]}
        assert ids == {("contacts", contact["id"]), ("todos", todo["id"])}

        # Filter by kind
        only_todos = auth_client.get("/api/v1/trash", params={"kind": "todos"}).json()
        assert len(only_todos["items"]) == 1
        assert only_todos["items"][0]["id"] == todo["id"]
        assert only_todos["total"] == 2  # total reflects all trash items

        # Search query
        searched = auth_client.get("/api/v1/trash", params={"q": "hopper"}).json()
        assert [item["id"] for item in searched["items"]] == [contact["id"]]

    def test_restore_item_returns_record_to_workspace(self, auth_client):
        contact = _create_and_delete_contact(auth_client, "Alan Turing")
        todo = _create_and_delete_todo(auth_client, "Restore me")

        res = auth_client.post(f"/api/v1/trash/contacts/{contact['id']}/restore")
        assert res.status_code == 200
        assert res.json() == {"id": contact["id"], "kind": "contacts", "restored": True}
        assert auth_client.get(f"/api/v1/contacts/{contact['id']}").status_code == 200

        res_todo = auth_client.post(f"/api/v1/trash/todos/{todo['id']}/restore")
        assert res_todo.status_code == 200
        assert auth_client.get("/api/v1/trash").json()["total"] == 0

    def test_purge_one_only_deletes_soft_deleted_records(self, auth_client):
        active = auth_client.post("/api/v1/contacts", json={"name": "Active User"}).json()
        # Active record cannot be purged via trash endpoint
        assert auth_client.delete(f"/api/v1/trash/contacts/{active['id']}").status_code == 404
        assert auth_client.get(f"/api/v1/contacts/{active['id']}").status_code == 200

        deleted = _create_and_delete_contact(auth_client, "Purge Me")
        assert auth_client.delete(f"/api/v1/trash/contacts/{deleted['id']}").status_code == 204
        assert auth_client.get("/api/v1/trash").json()["total"] == 0
        # Cannot restore after permanent purge
        assert auth_client.post(f"/api/v1/trash/contacts/{deleted['id']}/restore").status_code == 404

    def test_empty_trash_scoped_and_full(self, auth_client):
        _create_and_delete_contact(auth_client, "C1")
        _create_and_delete_contact(auth_client, "C2")
        _create_and_delete_todo(auth_client, "T1")

        # Empty only contacts
        res = auth_client.delete("/api/v1/trash", params={"kind": "contacts"})
        assert res.status_code == 200
        assert res.json() == {"purged": 2}
        assert auth_client.get("/api/v1/trash").json()["counts"] == {"todos": 1}

        # Empty remaining trash
        res_all = auth_client.delete("/api/v1/trash")
        assert res_all.status_code == 200
        assert res_all.json() == {"purged": 1}
        assert auth_client.get("/api/v1/trash").json()["total"] == 0

    def test_invalid_kind_returns_400(self, auth_client):
        assert auth_client.get("/api/v1/trash", params={"kind": "unknown"}).status_code == 400
        assert auth_client.post("/api/v1/trash/unknown/123/restore").status_code == 400
        assert auth_client.delete("/api/v1/trash/unknown/123").status_code == 400

    def test_ownership_isolation(self, auth_client, other_user_headers):
        deleted = _create_and_delete_contact(auth_client, "Private Contact")
        assert auth_client.get("/api/v1/trash", headers=other_user_headers).json()["total"] == 0
        assert (
            auth_client.post(
                f"/api/v1/trash/contacts/{deleted['id']}/restore", headers=other_user_headers
            ).status_code
            == 404
        )
        assert (
            auth_client.delete(
                f"/api/v1/trash/contacts/{deleted['id']}", headers=other_user_headers
            ).status_code
            == 404
        )

    def test_purge_expired_trash_only_removes_old_records(self, auth_client):
        old_contact = _create_and_delete_contact(auth_client, "Old Deleted")
        fresh_contact = _create_and_delete_contact(auth_client, "Fresh Deleted")

        db = get_db_client()
        with db.transaction() as session:
            row = session.get(Contact, old_contact["id"])
            assert row is not None
            row.deleted_at = utc_now() - timedelta(days=31)

        purged = purge_expired_trash(db, days=30, limit=100)
        assert purged == 1

        remaining_ids = [item["id"] for item in auth_client.get("/api/v1/trash").json()["items"]]
        assert remaining_ids == [fresh_contact["id"]]
