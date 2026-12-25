"""API tests: GET /bootstrap, GET /approvals, and scheduler/overview?include_intake=true."""


class TestBootstrap:
    def test_requires_auth(self, client, db):
        assert client.get("/api/v1/bootstrap").status_code == 401

    def test_returns_shell_payload(self, auth_client):
        res = auth_client.get("/api/v1/bootstrap")
        assert res.status_code == 200
        body = res.json()
        assert set(body) == {"user", "ui_preferences", "scheduler_timezone", "approvals", "notifications"}
        assert body["user"]["uid"]
        assert "preferences" in body["ui_preferences"]
        assert set(body["approvals"]) == {"whatsapp", "calls"}
        assert isinstance(body["approvals"]["whatsapp"], list)
        assert isinstance(body["approvals"]["calls"], list)
        assert set(body["notifications"]) == {"items", "next_cursor", "has_more"}


class TestUnifiedApprovals:
    def test_requires_auth(self, client, db):
        assert client.get("/api/v1/approvals").status_code == 401

    def test_returns_whatsapp_and_calls(self, auth_client):
        res = auth_client.get("/api/v1/approvals")
        assert res.status_code == 200
        body = res.json()
        assert body == {"whatsapp": [], "calls": []}


class TestSchedulerOverviewIntake:
    def test_include_intake_flag(self, auth_client):
        without_intake = auth_client.get("/api/v1/scheduler/overview")
        assert without_intake.status_code == 200
        assert "pending_intake" not in without_intake.json()

        with_intake = auth_client.get("/api/v1/scheduler/overview", params={"include_intake": "true"})
        assert with_intake.status_code == 200
        assert isinstance(with_intake.json().get("pending_intake"), list)
