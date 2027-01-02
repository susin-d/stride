"""Integration tests covering all newly implemented platform features."""

from dataclasses import replace
from datetime import date, datetime, timedelta

from app.core.config import settings
from app.services import ai_budget, reminders, totp, webrtc
from app.services.studio import commands as studio_commands
from app.services.webrtc import build_ice_servers


class TestTurnAndSandbox:
    def test_ice_servers_with_turn_secret(self, auth_client, monkeypatch):
        patched = replace(
            settings,
            turn_urls_raw="turn:turn.example.com:3478",
            turn_secret="super-secret-turn-key",
        )
        monkeypatch.setattr(webrtc, "settings", patched)
        res = auth_client.get("/api/v1/calls/ice-servers")
        assert res.status_code == 200
        body = res.json()
        assert body["turn_enabled"] is True
        turn_entry = next(s for s in body["ice_servers"] if "username" in s)
        assert turn_entry["urls"] == ["turn:turn.example.com:3478"]
        assert turn_entry["credential"]

    def test_ice_servers_stun_only_default(self, monkeypatch):
        monkeypatch.setattr(webrtc, "settings", replace(settings, turn_urls_raw=""))
        cfg = build_ice_servers("u1")
        assert cfg["turn_enabled"] is False
        assert len(cfg["ice_servers"]) >= 2

    def test_docker_sandbox_wraps_command(self, monkeypatch, tmp_path):
        monkeypatch.setattr(studio_commands, "_resolve_executable", lambda name: f"/usr/bin/{name}")
        wrapped = studio_commands._wrap_in_docker_sandbox(["/usr/bin/npm", "run", "build"], str(tmp_path))
        assert wrapped[0] == "/usr/bin/docker"
        assert "--cap-drop=ALL" in wrapped
        assert "--security-opt=no-new-privileges" in wrapped
        assert wrapped[-3:] == ["npm", "run", "build"]


class TestRecurringTasksAndFocus:
    def test_completing_recurring_todo_spawns_next_occurrence(self, auth_client):
        created = auth_client.post(
            "/api/v1/todos",
            json={
                "title": "Daily standup prep",
                "due_date": "2027-01-05",
                "recurrence_rule": "daily",
                "description": "Check blockers",
            },
        ).json()
        assert created["recurrence_rule"] == "daily"
        assert created["description"] == "Check blockers"

        res = auth_client.patch(f"/api/v1/todos/{created['id']}", json={"completed": True})
        assert res.status_code == 200

        all_todos = auth_client.get("/api/v1/todos").json()
        assert len(all_todos) == 2
        next_task = next(t for t in all_todos if t["id"] != created["id"])
        assert next_task["title"] == "Daily standup prep"
        assert next_task["due_date"] == "2027-01-06"
        assert next_task["completed"] is False

    def test_focus_session_accumulates_todo_actual_minutes(self, auth_client):
        todo = auth_client.post("/api/v1/todos", json={"title": "Deep work", "duration_minutes": 30}).json()
        started = auth_client.post(
            "/api/v1/focus/start",
            json={"title": "Deep work", "planned_minutes": 25, "todo_id": todo["id"]},
        )
        assert started.status_code == 201
        session_id = started.json()["id"]

        done = auth_client.post(
            f"/api/v1/focus/{session_id}/complete",
            json={"actual_minutes": 28, "notes": "Finished draft"},
        )
        assert done.status_code == 200
        assert done.json()["actual_minutes"] == 28

        refreshed = auth_client.get(f"/api/v1/todos/{todo['id']}").json()
        assert refreshed["actual_minutes"] == 28

        stats = auth_client.get("/api/v1/focus/stats").json()
        assert stats["completed_sessions"] == 1
        assert stats["total_actual_minutes"] == 28


class TestRemindersAndBookingAndSharing:
    def test_notification_preferences_and_quiet_hours(self, auth_client):
        res = auth_client.put(
            "/api/v1/notifications/preferences",
            json={"pre_block_minutes": 15, "quiet_hours_enabled": True, "quiet_hours_start": "22:00", "quiet_hours_end": "07:00"},
        )
        assert res.status_code == 200
        prefs = auth_client.get("/api/v1/notifications/preferences").json()
        assert prefs["pre_block_minutes"] == 15
        assert reminders.is_in_quiet_hours(prefs, datetime(2027, 1, 2, 23, 30)) is True
        assert reminders.is_in_quiet_hours(prefs, datetime(2027, 1, 2, 14, 0)) is False

    def test_booking_link_public_slots_and_conflict(self, auth_client):
        created = auth_client.post(
            "/api/v1/booking-links",
            json={"title": "Intro Call", "slug": "intro-call-test", "duration_minutes": 30},
        )
        assert created.status_code == 201

        pub = auth_client.get("/api/v1/public/booking/intro-call-test")
        assert pub.status_code == 200
        assert pub.json()["title"] == "Intro Call"

        tomorrow = (date.today() + timedelta(days=1)).isoformat()
        slots_res = auth_client.get(f"/api/v1/public/booking/intro-call-test/slots?date={tomorrow}")
        assert slots_res.status_code == 200
        slots = slots_res.json()["slots"]
        assert len(slots) > 0

        first_slot = slots[0]["start_at"]
        booked = auth_client.post(
            "/api/v1/public/booking/intro-call-test/book",
            json={"start_at": first_slot, "guest_name": "Guest", "guest_email": "guest@example.com"},
        )
        assert booked.status_code == 201

        # Double-booking same slot must conflict (409)
        dup = auth_client.post(
            "/api/v1/public/booking/intro-call-test/book",
            json={"start_at": first_slot, "guest_name": "Guest 2", "guest_email": "g2@example.com"},
        )
        assert dup.status_code == 409

    def test_workspace_sharing_public_and_revoke(self, auth_client):
        doc_res = auth_client.put(
            "/api/v1/documents/spec-1",
            json={
                "name": "Shared Spec",
                "description": "Hello",
                "category": "Specs",
                "modified_at": "2027-01-02T12:00:00Z",
                "url": "https://example.com/spec",
            },
        )
        assert doc_res.status_code in (200, 201)
        doc = doc_res.json()
        share = auth_client.post(
            "/api/v1/shares",
            json={"resource_kind": "documents", "resource_id": doc["id"], "is_public": True},
        )
        assert share.status_code == 201
        token = share.json()["public_token"]
        assert token

        public_view = auth_client.get(f"/api/v1/shares/public/{token}")
        assert public_view.status_code == 200
        assert public_view.json()["resource"]["name"] == "Shared Spec"

        assert auth_client.delete(f"/api/v1/shares/{share.json()['id']}").status_code == 204
        assert auth_client.get(f"/api/v1/shares/public/{token}").status_code == 404


class TestTwoFactorPortabilityAndBudget:
    def test_totp_2fa_full_lifecycle(self, auth_client):
        assert auth_client.get("/api/v1/auth/2fa/status").json()["enabled"] is False
        setup = auth_client.post("/api/v1/auth/2fa/setup").json()
        secret = setup["secret"]
        assert setup["otpauth_uri"].startswith("otpauth://totp/")

        code = totp.generate_totp_code(secret)
        enabled = auth_client.post("/api/v1/auth/2fa/enable", json={"code": code})
        assert enabled.status_code == 200
        backup_codes = enabled.json()["backup_codes"]
        assert len(backup_codes) == 8

        # Verify using a backup code
        assert auth_client.post("/api/v1/auth/2fa/verify", json={"code": backup_codes[0]}).status_code == 200
        # Same backup code cannot be reused
        assert auth_client.post("/api/v1/auth/2fa/verify", json={"code": backup_codes[0]}).status_code == 400

        # Disable with valid TOTP
        code2 = totp.generate_totp_code(secret)
        assert auth_client.post("/api/v1/auth/2fa/disable", json={"code": code2}).status_code == 200
        assert auth_client.get("/api/v1/auth/2fa/status").json()["enabled"] is False

    def test_export_and_import_json_and_csv(self, auth_client):
        auth_client.post("/api/v1/todos", json={"title": "Exported task", "priority": "high"})
        bundle = auth_client.get("/api/v1/export").json()
        assert bundle["counts"]["todos"] == 1

        csv_res = auth_client.get("/api/v1/export/csv?resource=todos")
        assert csv_res.status_code == 200
        assert "Exported task" in csv_res.text

        imp_csv = auth_client.post(
            "/api/v1/import/csv",
            json={"csv_text": "title,priority,status\nImported CSV Task,urgent,todo\n"},
        )
        assert imp_csv.status_code == 200
        assert imp_csv.json()["total"] == 1

    def test_ai_cost_estimation_and_budget_endpoints(self, auth_client):
        assert ai_budget.estimate_cost_usd("gpt-4o-mini", 1_000_000, 1_000_000) == 0.75
        assert ai_budget.estimate_cost_usd("openrouter/free", 500_000, 500_000) == 0.0

        updated = auth_client.put(
            "/api/v1/usage/budget",
            json={"enabled": True, "monthly_soft_cap_usd": 5.0, "monthly_hard_cap_usd": 20.0},
        )
        assert updated.status_code == 200
        body = updated.json()
        assert body["enabled"] is True
        assert body["monthly_soft_cap_usd"] == 5.0
        assert body["monthly_hard_cap_usd"] == 20.0
