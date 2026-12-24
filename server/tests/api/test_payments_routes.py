"""API tests: /payments routes."""

from datetime import date, timedelta

import pytest

BASE = "/api/v1/payments"


def _create(client, **fields):
    res = client.post(BASE, json={"title": "Netflix", "due_date": "2099-01-31", **fields})
    assert res.status_code == 201, res.text
    return res.json()


def _list(client):
    return client.get(BASE).json()["items"]


def _change(client, payment, body):
    res = client.patch(f"{BASE}/{payment['id']}", json=body)
    assert res.status_code == 200, res.text
    return res.json()


def _pay(client, payment):
    res = client.post(f"{BASE}/{payment['id']}/pay")
    assert res.status_code == 200
    return res.json()


def test_create_and_list(auth_client):
    created = _create(auth_client, kind="subscription", amount=9.99, currency="EUR", repeats="monthly", auto_pay=True)
    assert (created["amount"], created["currency"], created["billing_day"]) == (9.99, "EUR", 31)
    assert created["reminder_days"] == 3
    assert _list(auth_client) == [created]


@pytest.mark.parametrize("fields", [
    {"title": ""}, {"amount": -1}, {"currency": "usd"}, {"repeats": "daily"}, {"kind": "loan"},
    {"due_date": None}, {"due_date": "0001-01-01"}, {"reminder_days": 31},
])
def test_invalid_values_rejected(auth_client, fields):
    assert auth_client.post(BASE, json={"title": "Rent", "due_date": "2099-01-31"} | fields).status_code == 422


@pytest.mark.parametrize("body", [{}, {"title": None}, {"due_date": None}, {"repeats": None}])
def test_invalid_change_rejected(auth_client, body):
    assert auth_client.patch(f"{BASE}/{_create(auth_client)['id']}", json=body).status_code == 422


def test_paying_moves_to_the_next_deadline_and_keeps_the_billing_day(auth_client):
    payment = _create(auth_client, repeats="monthly")
    february = _pay(auth_client, payment)
    assert (february["due_date"], february["completed"]) == ("2099-02-28", False)
    assert february["last_paid_on"]
    # Saving the form without a new date must not turn the 31st into the 28th
    _change(auth_client, payment, {"title": "Rent", "due_date": "2099-02-28"})
    assert _pay(auth_client, payment)["due_date"] == "2099-03-31"


def test_paying_can_be_undone(auth_client):
    payment = _create(auth_client, repeats="monthly")
    _pay(auth_client, payment)
    fields = ("due_date", "billing_day", "last_paid_on", "completed")
    restored = _change(auth_client, payment, {name: payment[name] for name in fields})
    assert all(restored[name] == payment[name] for name in fields)


def test_a_one_time_payment_is_finished_until_it_repeats(auth_client):
    payment = _create(auth_client)
    paid = _pay(auth_client, payment)
    assert (paid["completed"], paid["due_date"]) == (True, "2099-01-31")
    assert _change(auth_client, payment, {"repeats": "yearly"})["completed"] is False


def test_only_automatic_payments_move_on_by_themselves(auth_client):
    past = (date.today() - timedelta(days=10)).isoformat()
    assert _create(auth_client, due_date=past, repeats="weekly")["due_date"] == past
    renewed = _create(auth_client, due_date=past, repeats="weekly", auto_pay=True)
    assert renewed["due_date"] > past
    assert date.fromisoformat(renewed["due_date"]) >= date.today() - timedelta(days=1)


def test_delete_then_restore(auth_client):
    payment = _create(auth_client)
    url = f"{BASE}/{payment['id']}"
    assert auth_client.delete(url).status_code == 204
    assert _list(auth_client) == []
    assert auth_client.delete(url).status_code == 404
    assert auth_client.post(f"{url}/restore").status_code == 200
    assert len(_list(auth_client)) == 1


def test_missing_payment_404(auth_client):
    assert auth_client.patch(f"{BASE}/ghost", json={"title": "x"}).status_code == 404
    for path in ("pay", "restore"):
        assert auth_client.post(f"{BASE}/ghost/{path}").status_code == 404
