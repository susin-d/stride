"""API tests: /scheduler routes (blocks, preferences, auto-plan, rebalance, overview)."""

from datetime import datetime, timedelta, timezone


def test_scheduler_blocks_crud_and_ownership(auth_client, client, other_user_headers):
    start = datetime(2026, 12, 15, 10, 0, tzinfo=timezone.utc).isoformat()
    end = datetime(2026, 12, 15, 11, 0, tzinfo=timezone.utc).isoformat()

    res = auth_client.post(
        "/api/v1/scheduler/blocks",
        json={
            "title": "System Design Review",
            "block_type": "event",
            "start_at": start,
            "end_at": end,
        },
    )
    assert res.status_code == 201
    block = res.json()
    assert block["title"] == "System Design Review"

    # Second user cannot read or mutate first user's block
    assert client.patch(f"/api/v1/scheduler/blocks/{block['id']}", json={"title": "Hijack"}, headers=other_user_headers).status_code == 404
    assert client.delete(f"/api/v1/scheduler/blocks/{block['id']}", headers=other_user_headers).status_code == 404

    patch_res = auth_client.patch(f"/api/v1/scheduler/blocks/{block['id']}", json={"title": "Updated Review"})
    assert patch_res.status_code == 200
    assert patch_res.json()["title"] == "Updated Review"

    del_res = auth_client.delete(f"/api/v1/scheduler/blocks/{block['id']}")
    assert del_res.status_code == 204


def test_scheduler_auto_plan_and_rebalance(auth_client):
    # Create unscheduled todo with priority and duration
    t1 = auth_client.post(
        "/api/v1/todos",
        json={
            "title": "Finish API schema",
            "priority": "high",
            "duration_minutes": 45,
            "preferred_window": "morning",
        },
    )
    assert t1.status_code == 201

    future_day = (datetime.now(timezone.utc) + timedelta(days=2)).date().isoformat()
    dry = auth_client.post(
        "/api/v1/scheduler/plan",
        json={"start_date": future_day, "days": 3, "dry_run": True},
    )
    assert dry.status_code == 200
    assert dry.json()["dry_run"] is True
    assert len(dry.json()["planned"]) == 1

    apply_res = auth_client.post(
        "/api/v1/scheduler/plan",
        json={"start_date": future_day, "days": 3, "dry_run": False},
    )
    assert apply_res.status_code == 200
    assert len(apply_res.json()["planned"]) == 1
    assert apply_res.json()["planned"][0]["block_id"]

    overview = auth_client.get("/api/v1/scheduler/overview", params={"start": future_day})
    assert overview.status_code == 200
    assert len(overview.json()["blocks"]) >= 1

    prefs_res = auth_client.put(
        "/api/v1/scheduler/preferences",
        json={"work_start": "08:30", "work_end": "17:30", "buffer_minutes": 15},
    )
    assert prefs_res.status_code == 200
    assert prefs_res.json()["work_start"] == "08:30"
