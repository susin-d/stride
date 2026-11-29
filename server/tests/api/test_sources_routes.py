"""API tests: /scheduler/sources CRUD, ownership isolation, and signed webhook validation."""


def test_sources_crud_and_webhook_secret_gate(auth_client, client, other_user_headers):
    res = auth_client.post(
        "/api/v1/scheduler/sources",
        json={
            "provider": "webhook",
            "label": "Zapier Inbox",
            "auto_apply": False,
        },
    )
    assert res.status_code == 201
    created = res.json()
    assert created["provider"] == "webhook"
    assert created["webhook_secret"]
    source_id = created["id"]

    # Second user cannot modify or delete
    assert (
        client.patch(
            f"/api/v1/scheduler/sources/{source_id}",
            json={"label": "Hijack"},
            headers=other_user_headers,
        ).status_code
        == 404
    )

    # Reject missing or invalid webhook secret
    bad_wh = client.post(
        f"/api/v1/scheduler/webhooks/{source_id}",
        json={"text": "Finish report tomorrow"},
        headers={"X-Stride-Secret": "wrong-secret"},
    )
    assert bad_wh.status_code == 401

    # Valid secret accepted
    good_wh = client.post(
        f"/api/v1/scheduler/webhooks/{source_id}",
        json={"text": "Finish report tomorrow"},
        headers={"X-Stride-Secret": created["webhook_secret"]},
    )
    assert good_wh.status_code == 202
    assert good_wh.json()["accepted"] is True

    del_res = auth_client.delete(f"/api/v1/scheduler/sources/{source_id}")
    assert del_res.status_code == 204
