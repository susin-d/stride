"""API tests: GET /dashboard-overview aggregate."""

JOB_PAYLOAD = {
    "company": "Acme Corp",
    "role": "Frontend Engineer",
    "status": "Applied",
    "location": "Remote",
    "work_type": "Full-time",
    "salary": "$120k",
}

PROJECT_PAYLOAD = {
    "name": "Stride Web",
    "status": "Planning",
    "progress": 10,
    "members": 2,
    "technologies": ["React"],
}

TODO_PAYLOAD = {"title": "Overview todo"}


class TestDashboardOverview:
    def test_requires_auth(self, client, db):
        assert client.get("/api/v1/dashboard-overview").status_code == 401

    def test_empty_shape(self, auth_client):
        res = auth_client.get("/api/v1/dashboard-overview", params={"limit": 3})
        assert res.status_code == 200
        body = res.json()
        assert set(body) == {"jobs", "projects", "hackathons", "notifications", "contests", "todos", "documents", "payments", "totals"}
        for key in set(body) - {"totals"}:
            assert set(body[key]) == {"items", "next_cursor", "has_more"}
            assert isinstance(body[key]["items"], list)

    def test_includes_created_records(self, auth_client):
        assert auth_client.post("/api/v1/jobs", json=JOB_PAYLOAD).status_code == 201
        assert auth_client.post("/api/v1/projects", json=PROJECT_PAYLOAD).status_code == 201
        assert auth_client.post("/api/v1/todos", json=TODO_PAYLOAD).status_code == 201
        body = auth_client.get("/api/v1/dashboard-overview", params={"limit": 3}).json()
        assert any(j["company"] == "Acme Corp" for j in body["jobs"]["items"])
        assert any(p["name"] == "Stride Web" for p in body["projects"]["items"])
        assert any(t["title"] == "Overview todo" for t in body["todos"]["items"])

    def test_limit_validation(self, auth_client):
        assert auth_client.get("/api/v1/dashboard-overview", params={"limit": 0}).status_code == 422
        assert auth_client.get("/api/v1/dashboard-overview", params={"limit": 99}).status_code == 422

    def test_ownership_isolation(self, auth_client, other_user_headers):
        auth_client.post("/api/v1/jobs", json=JOB_PAYLOAD)
        other = auth_client.get("/api/v1/dashboard-overview", headers=other_user_headers).json()
        assert other["jobs"]["items"] == []

    def test_mutation_invalidates_overview(self, auth_client):
        before = auth_client.get("/api/v1/dashboard-overview", params={"limit": 3}).json()
        assert before["jobs"]["items"] == []
        auth_client.post("/api/v1/jobs", json=JOB_PAYLOAD)
        after = auth_client.get("/api/v1/dashboard-overview", params={"limit": 3}).json()
        assert len(after["jobs"]["items"]) == 1


class TestDashboardTotals:
    def test_totals_count_more_than_the_shown_records(self, auth_client):
        for index in range(5):
            auth_client.post("/api/v1/todos", json={"title": f"Open {index}"})
            auth_client.post("/api/v1/jobs", json={**JOB_PAYLOAD, "status": "Offer" if index == 0 else "Applied"})
            auth_client.post("/api/v1/projects", json={**PROJECT_PAYLOAD, "name": f"Project {index}"})
        auth_client.post("/api/v1/todos", json={"title": "Finished", "completed": True})

        body = auth_client.get("/api/v1/dashboard-overview", params={"limit": 3}).json()
        assert len(body["todos"]["items"]) == 5, "every open task, so that the due-date groups are right"
        assert len(body["jobs"]["items"]) == len(body["projects"]["items"]) == 3
        assert body["totals"]["completed_todos"] == 1
        assert body["totals"]["projects"] == 5
        assert body["totals"]["jobs_by_status"] == {"Applied": 4, "Offer": 1}
        assert body["totals"]["hackathons"] == len(body["hackathons"]["items"])
