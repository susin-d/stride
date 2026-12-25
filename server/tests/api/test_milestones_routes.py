"""API tests: /milestones routes and the kanban fields on /todos."""

import pytest

BASE = "/api/v1/milestones"


@pytest.fixture()
def milestone(auth_client):
    res = auth_client.post(BASE, json={"title": "Beta launch", "due_date": "2026-09-30"})
    assert res.status_code == 201
    return res.json()


def _titles(client):
    return [item["title"] for item in client.get(BASE).json()["items"]]


class TestMilestoneCrud:
    def test_create_and_list(self, auth_client, milestone):
        assert milestone["id"]
        assert milestone["due_date"] == "2026-09-30"
        assert _titles(auth_client) == ["Beta launch"]

    def test_blank_title_rejected(self, auth_client):
        assert auth_client.post(BASE, json={"title": ""}).status_code == 422

    def test_rename_and_clear_due_date(self, auth_client, milestone):
        res = auth_client.patch(f"{BASE}/{milestone['id']}", json={"title": "GA", "due_date": None})
        assert res.status_code == 200
        assert (res.json()["title"], res.json()["due_date"]) == ("GA", None)
        assert _titles(auth_client) == ["GA"]

    @pytest.mark.parametrize("body", [{}, {"title": None}])
    def test_invalid_patch_rejected(self, auth_client, milestone, body):
        assert auth_client.patch(f"{BASE}/{milestone['id']}", json=body).status_code == 422

    def test_defaults_to_task_progress(self, milestone):
        assert (milestone["progress_current"], milestone["progress_target"], milestone["progress_unit"]) == (0, None, None)

    def test_number_progress_can_be_set_updated_and_cleared(self, auth_client):
        body = {"title": "LeetCode", "progress_current": 300, "progress_target": 900, "progress_unit": "problems"}
        url = f"{BASE}/{auth_client.post(BASE, json=body).json()['id']}"
        saved = auth_client.patch(url, json={"progress_current": 301.5}).json()
        assert (saved["progress_current"], saved["progress_target"], saved["progress_unit"]) == (301.5, 900, "problems")
        assert auth_client.patch(url, json={"progress_target": None}).json()["progress_target"] is None

    @pytest.mark.parametrize("body", [{"progress_target": 0}, {"progress_current": -1}, {"progress_current": None}])
    def test_invalid_progress_rejected(self, auth_client, milestone, body):
        assert auth_client.patch(f"{BASE}/{milestone['id']}", json=body).status_code == 422

    def test_missing_milestone_404(self, auth_client):
        assert auth_client.patch(f"{BASE}/ghost", json={"title": "x"}).status_code == 404
        assert auth_client.delete(f"{BASE}/ghost").status_code == 404
        assert auth_client.post(f"{BASE}/ghost/restore").status_code == 404

    def test_delete_then_restore_keeps_task_link(self, auth_client, milestone):
        todo = auth_client.post("/api/v1/todos", json={"title": "Ship", "milestone_id": milestone["id"]}).json()
        assert auth_client.delete(f"{BASE}/{milestone['id']}").status_code == 204
        assert _titles(auth_client) == []
        assert auth_client.post(f"{BASE}/{milestone['id']}/restore").status_code == 200
        assert _titles(auth_client) == ["Beta launch"]
        assert auth_client.get(f"/api/v1/todos/{todo['id']}").json()["milestone_id"] == milestone["id"]


class TestTodoKanbanStatus:
    @pytest.fixture()
    def todo(self, auth_client):
        return auth_client.post("/api/v1/todos", json={"title": "Card"}).json()

    def _patch(self, client, todo, body):
        res = client.patch(f"/api/v1/todos/{todo['id']}", json=body)
        assert res.status_code == 200
        return client.get(f"/api/v1/todos/{todo['id']}").json()

    def test_new_task_starts_in_todo(self, todo):
        assert (todo["status"], todo["completed"]) == ("todo", False)

    def test_moving_card_updates_completed(self, auth_client, todo):
        assert self._patch(auth_client, todo, {"status": "in_progress"})["completed"] is False
        assert self._patch(auth_client, todo, {"status": "done"})["completed"] is True

    def test_ticking_task_moves_card(self, auth_client, todo):
        assert self._patch(auth_client, todo, {"completed": True})["status"] == "done"
        assert self._patch(auth_client, todo, {"completed": False})["status"] == "todo"

    def test_other_edits_keep_status(self, auth_client, todo):
        self._patch(auth_client, todo, {"status": "in_progress"})
        assert self._patch(auth_client, todo, {"title": "Renamed"})["status"] == "in_progress"

    def test_milestone_can_be_assigned_and_cleared(self, auth_client, todo, milestone):
        assert self._patch(auth_client, todo, {"milestone_id": milestone["id"]})["milestone_id"] == milestone["id"]
        assert self._patch(auth_client, todo, {"milestone_id": None})["milestone_id"] is None

    def test_invalid_status_rejected(self, auth_client, todo):
        assert auth_client.patch(f"/api/v1/todos/{todo['id']}", json={"status": "Bad Status!"}).status_code == 422
        assert auth_client.patch(f"/api/v1/todos/{todo['id']}", json={"status": ""}).status_code == 422

    def test_custom_columns_roundtrip_and_task_move(self, auth_client, todo):
        defaults = auth_client.get("/api/v1/todos/columns")
        assert defaults.status_code == 200
        assert [c["id"] for c in defaults.json()["columns"]] == ["todo", "in_progress", "done"]

        updated = auth_client.put(
            "/api/v1/todos/columns",
            json={
                "columns": [
                    {"id": "todo", "label": "To do"},
                    {"id": "in_progress", "label": "In progress"},
                    {"id": "review", "label": "Review"},
                    {"id": "done", "label": "Done"},
                ]
            },
        )
        assert updated.status_code == 200
        assert [c["id"] for c in updated.json()["columns"]] == ["todo", "in_progress", "review", "done"]

        moved = self._patch(auth_client, todo, {"status": "review"})
        assert (moved["status"], moved["completed"]) == ("review", False)
