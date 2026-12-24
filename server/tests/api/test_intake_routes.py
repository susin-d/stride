"""API tests: /scheduler/intake (quick-drop, ICS file upload, triage approve/dismiss)."""


def test_quick_drop_ics_and_triage_approve_dismiss(auth_client):
    ics_payload = (
        "BEGIN:VCALENDAR\n"
        "BEGIN:VEVENT\n"
        "UID:quick-1\n"
        "DTSTART:20261220T140000Z\n"
        "DTEND:20261220T150000Z\n"
        "SUMMARY:Architecture Sync\n"
        "END:VEVENT\n"
        "END:VCALENDAR\n"
    )
    # Stage into pending triage queue (auto_apply=False)
    drop_res = auth_client.post(
        "/api/v1/scheduler/intake/quick-drop",
        json={"text": ics_payload, "source_label": "Manual ICS", "auto_apply": False},
    )
    assert drop_res.status_code == 201
    items = drop_res.json()
    assert len(items) == 1
    assert items[0]["status"] == "pending"
    item_id = items[0]["id"]

    # List pending
    list_res = auth_client.get("/api/v1/scheduler/intake", params={"status": "pending"})
    assert list_res.status_code == 200
    assert any(i["id"] == item_id for i in list_res.json())

    # Approve into timetable
    app_res = auth_client.post(
        f"/api/v1/scheduler/intake/{item_id}/approve",
        json={"title": "Architecture Sync (Confirmed)", "auto_slot": True},
    )
    assert app_res.status_code == 200
    assert app_res.json()["status"] == "approved"
    assert app_res.json()["target_record_id"]

    # Upload a second ICS file and dismiss it
    file_res = auth_client.post(
        "/api/v1/scheduler/intake/quick-drop-file",
        files={"file": ("class.ics", ics_payload.encode("utf-8"), "text/calendar")},
        data={"auto_apply": "false"},
    )
    assert file_res.status_code == 201
    dismiss_id = file_res.json()[0]["id"]
    dis_res = auth_client.post(f"/api/v1/scheduler/intake/{dismiss_id}/dismiss")
    assert dis_res.status_code == 200
    assert dis_res.json()["status"] == "dismissed"


def test_dropped_calendar_uses_the_zones_it_names(auth_client):
    auth_client.put("/api/v1/scheduler/preferences", json={"timezone": "Asia/Kolkata"})
    event = "BEGIN:VEVENT\nSUMMARY:{}\nDTSTART{}\nEND:VEVENT\n"
    ics = "BEGIN:VCALENDAR\n" + event.format("Call", ";TZID=Europe/Berlin:20990115T100000") + event.format(
        "Holiday", ";VALUE=DATE:20990116") + "END:VCALENDAR"
    res = auth_client.post(
        "/api/v1/scheduler/intake/quick-drop-file",
        files={"file": ("a.ics", ics.encode(), "text/calendar")}, data={"auto_apply": "true"},
    )
    assert res.status_code == 201
    blocks = {b["title"]: b for b in auth_client.get("/api/v1/scheduler/blocks").json()}
    assert (blocks["Call"]["start_at"][:16], blocks["Call"]["all_day"]) == ("2099-01-15T09:00", False)
    assert (blocks["Holiday"]["start_at"][:16], blocks["Holiday"]["all_day"]) == ("2099-01-15T18:30", True)
