"""API tests: /links routes, and what follows from links."""

import pytest

from app.models import Call, WhatsAppChat
from app.services.eve.chat_context import ChatContext
from app.services.eve.dispatcher import dispatch_tool
from app.services.links.found import same_phone
from tests.support.auth import TEST_USER, TEST_USER_2, auth_headers
from tests.support.db import get_sql_client, seed_user

API = "/api/v1"
UID = TEST_USER["uid"]
BODIES = {
    "todos": {"title": "Write tests"},
    "projects": {"name": "Stride", "progress": 40},
    "milestones": {"title": "Beta"},
    "contacts": {"name": "Ada", "company": "Acme", "phone": "+1 415 555 0100", "email": "ada@acme.test"},
    "jobs": {"company": "ACME ", "role": "Engineer"},
    "hackathons": {"title": "Hack", "starts_at": "2099-01-01T10:00:00Z", "ends_at": "2099-01-02T10:00:00Z"},
    "payments": {"title": "Hosting", "amount": 12, "due_date": "2099-01-31"},
}


def _create(client, kind, **fields):
    res = client.post(f"{API}/{kind}", json=BODIES[kind] | fields)
    assert res.status_code == 201, res.text
    return res.json()["id"]


def _link(client, first, second):
    body = {"first": dict(zip(("kind", "id"), first)), "second": dict(zip(("kind", "id"), second))}
    return client.post(f"{API}/links", json=body)


def _linked(client, kind, record_id):
    res = client.get(f"{API}/links", params={"kind": kind, "record_id": record_id})
    assert res.status_code == 200, res.text
    return res.json()


def _project(client, project_id):
    return client.get(f"{API}/projects/{project_id}").json()


@pytest.mark.parametrize("kind", [kind for kind in BODIES if kind != "projects"])
def test_any_record_links_with_a_project_and_shows_on_both_sides(auth_client, kind):
    project, other = _create(auth_client, "projects"), _create(auth_client, kind)
    created = _link(auth_client, (kind, other), ("projects", project))
    assert created.status_code == 201
    (from_project,), (from_other,) = _linked(auth_client, "projects", project), _linked(auth_client, kind, other)
    assert (from_project["kind"], from_project["id"]) == (kind, other)
    assert (from_other["title"], from_other["link_id"]) == ("Stride", created.json()["id"])


def test_linking_twice_keeps_one_link_and_unlinking_removes_it(auth_client):
    project, todo = ("projects", _create(auth_client, "projects")), ("todos", _create(auth_client, "todos"))
    first, second = _link(auth_client, project, todo), _link(auth_client, todo, project)
    assert first.json() == second.json()
    assert auth_client.delete(f"{API}/links/{first.json()['id']}").status_code == 204
    assert _linked(auth_client, *project) == []
    assert auth_client.delete(f"{API}/links/{first.json()['id']}").status_code == 404


def test_only_own_existing_records_can_be_linked(auth_client, client):
    todo = ("todos", _create(auth_client, "todos"))
    assert _link(auth_client, todo, todo).status_code == 422
    assert _link(auth_client, todo, ("projects", "missing")).status_code == 404
    assert _link(auth_client, todo, ("calls", "x")).status_code == 422
    seed_user(uid=TEST_USER_2["uid"], email=TEST_USER_2["email"])
    link = _link(auth_client, todo, ("projects", _create(auth_client, "projects"))).json()["id"]
    stranger = auth_headers(TEST_USER_2)
    query = {"kind": "todos", "record_id": todo[1]}
    assert client.get(f"{API}/links", params=query, headers=stranger).status_code == 404
    assert client.delete(f"{API}/links/{link}", headers=stranger).status_code == 404


def test_a_deleted_record_is_hidden_until_it_is_restored(auth_client):
    project, todo = _create(auth_client, "projects"), _create(auth_client, "todos")
    _link(auth_client, ("projects", project), ("todos", todo))
    auth_client.delete(f"{API}/todos/{todo}")
    assert _linked(auth_client, "projects", project) == []
    auth_client.post(f"{API}/todos/{todo}/restore")
    assert len(_linked(auth_client, "projects", project)) == 1


def test_project_progress_follows_its_tasks(auth_client):
    project, milestone = _create(auth_client, "projects"), _create(auth_client, "milestones")
    assert (_project(auth_client, project)["progress"], _project(auth_client, project)["task_count"]) == (40, 0)
    linked = _create(auth_client, "todos", milestone_id=milestone)
    _create(auth_client, "todos", milestone_id=milestone)
    link = _link(auth_client, ("projects", project), ("todos", linked)).json()["id"]
    # The first task belongs to both, and counts once
    milestone_link = _link(auth_client, ("milestones", milestone), ("projects", project)).json()["id"]
    auth_client.patch(f"{API}/todos/{linked}", json={"completed": True})
    now = _project(auth_client, project)
    assert (now["progress"], now["task_count"], now["tasks_done"]) == (50, 2, 1)
    assert auth_client.get(f"{API}/projects").json()["items"][0]["progress"] == 50
    auth_client.delete(f"{API}/milestones/{milestone}")
    assert _project(auth_client, project)["progress"] == 100
    for link_id in (link, milestone_link):
        auth_client.delete(f"{API}/links/{link_id}")
    assert _project(auth_client, project)["progress"] == 40


def test_links_the_records_already_have_are_found(auth_client):
    milestone = _create(auth_client, "milestones")
    todo = _create(auth_client, "todos", milestone_id=milestone)
    (found,) = _linked(auth_client, "todos", todo)
    assert (found["id"], found["link_id"], bool(found["reason"])) == (milestone, None, True)
    assert _linked(auth_client, "milestones", milestone)[0]["id"] == todo
    # Linking them by hand as well does not list them twice
    _link(auth_client, ("todos", todo), ("milestones", milestone))
    (linked,) = _linked(auth_client, "todos", todo)
    assert linked["link_id"]


def test_a_contact_finds_its_job_chat_and_calls(auth_client, db):
    contact, job = _create(auth_client, "contacts"), _create(auth_client, "jobs")
    with get_sql_client().transaction() as session:
        session.add(WhatsAppChat(user_id=UID, id="1415@s", name="Ada", phone_number="14155550100"))
        session.add(WhatsAppChat(user_id=UID, id="other@s", name="Bob", phone_number="14155550199"))
        session.add(Call(id="c1", caller_id=UID, receiver_id="phone", provider="twilio", phone_number="+14155550100"))
        session.add(Call(id="c2", caller_id="x", receiver_id="y", provider="twilio", phone_number="+14155550100"))
    found = {(item["kind"], item["id"]) for item in _linked(auth_client, "contacts", contact)}
    assert found == {("jobs", job), ("whatsapp_chats", "1415@s"), ("calls", "c1")}
    assert _linked(auth_client, "jobs", job)[0]["id"] == contact


@pytest.mark.parametrize(("first", "second", "same"), [
    ("+1 (415) 555-0100", "4155550100", True), ("0171 2345678", "+49 171 2345678", True),
    ("100", "4155550100", False), (None, None, False), ("4155550100", "4155550101", False),
])
def test_phone_numbers_match_without_their_country_code(first, second, same):
    assert same_phone(first, second) is same


def test_search_finds_records_of_all_kinds_and_takes_text_literally(auth_client):
    _create(auth_client, "todos", title="Acme 100% done")
    _create(auth_client, "contacts")

    def search(**params):
        return {item["kind"] for item in auth_client.get(f"{API}/links/search", params=params).json()}

    assert search(q="acme") == {"todos", "contacts"}
    assert search(q="acme", kind="todos") == {"todos"}
    assert search(q="%") == {"todos"}
    assert search() == {"todos", "contacts"}


def test_eve_links_records_and_keeps_private_ones_from_others(auth_client):
    database = get_sql_client()
    project, payment = _create(auth_client, "projects"), _create(auth_client, "payments")
    pair = {
        "resource": "projects", "record_id": f"project-{project}",
        "other_resource": "payments", "other_record_id": payment,
    }
    dispatch_tool(database, UID, "link_records", pair)
    record = {"resource": "projects", "record_id": project}
    assert dispatch_tool(database, UID, "list_linked_records", record)[0]["linked"][0]["title"] == "Hosting"

    def ask(read_only, name, **arguments):
        context = ChatContext(database, UID, "", None, None, [], read_only=read_only)
        return str(context.run_tool(name, arguments)[0])

    for name, arguments in (
        ("search_workspace", {"query": "hosting"}),
        ("workspace_insight", {"kind": "export_workspace_summary"}),
        ("workspace_insight", {"kind": "summarize_calendar_day", "date": "2099-01-31"}),
    ):
        assert "Hosting" in ask(False, name, **arguments)
        assert "Hosting" not in ask(True, name, **arguments)
    with pytest.raises(ValueError):
        ask(True, "list_workspace_records", resource="payments")
    assert "error" in ask(True, "list_linked_records", **record)
    dispatch_tool(database, UID, "unlink_records", pair)
    assert dispatch_tool(database, UID, "list_linked_records", record)[0]["linked"] == []


@pytest.mark.parametrize("resource", ["milestones", "contacts", "payments"])
def test_eve_manages_the_new_resources(auth_client, resource):
    database = get_sql_client()

    def run(name, **arguments):
        return dispatch_tool(database, UID, name, {"resource": resource, **arguments})[0]

    record = run("create_workspace_record", data=dict(BODIES[resource]))["record"]
    field = "name" if resource == "contacts" else "title"
    assert run("update_workspace_record", record_id=record["id"], changes={field: "New"})["record"][field] == "New"
    run("delete_workspace_record", record_id=record["id"])
    assert run("list_workspace_records")["total"] == 0
    run("restore_workspace_record", record_id=record["id"])
    assert run("list_workspace_records")["total"] == 1
