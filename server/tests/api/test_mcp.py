"""API tests: the MCP server and its tokens."""

import base64
import json

import pytest

from app.core.auth import forget_session_checks
from tests.support.auth import TEST_USER_2, auth_headers

URL = "/api/v1/mcp"
MODERN = "2026-07-28"
PREFIX = "io.modelcontextprotocol/"


@pytest.fixture(autouse=True)
def _fresh_session_checks():
    forget_session_checks()


def _token(client, user=None, name="Claude Code"):
    res = client.post(f"{URL}/tokens", json={"name": name}, headers=auth_headers(user))
    assert res.status_code == 201, res.text
    return res.json()["token"]


@pytest.fixture()
def token(client):
    return _token(client)


def _send(client, token, method, params=None, **headers):
    message = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}
    return client.post(URL, json=message, headers={"Authorization": f"Bearer {token}", **headers})


def _send_modern(client, token, method, params=None, version=MODERN, **headers):
    meta = {f"{PREFIX}protocolVersion": version, f"{PREFIX}clientCapabilities": {}}
    params = {**(params or {}), "_meta": meta}
    standard = {"MCP-Protocol-Version": version, "Mcp-Method": method}
    if "name" in params:
        standard["Mcp-Name"] = params["name"]
    return _send(client, token, method, params, **{**standard, **headers})


def _call(client, token, name, **arguments):
    result = _send(client, token, "tools/call", {"name": name, "arguments": arguments}).json()["result"]
    return json.loads(result["content"][0]["text"]), result["isError"]


class TestTokens:
    def test_login_tokens_and_mcp_tokens_are_kept_apart(self, client, token):
        assert client.get("/api/v1/todos", headers={"Authorization": f"Bearer {token}"}).status_code == 401
        assert client.post(URL, json={}, headers=auth_headers()).status_code == 401

    def test_a_token_cannot_make_another(self, client, token):
        res = client.post(f"{URL}/tokens", json={"name": "x"}, headers={"Authorization": f"Bearer {token}"})
        assert res.status_code == 401

    def test_missing_token_names_the_scheme(self, client):
        res = client.post(URL, json={})
        assert res.status_code == 401
        assert res.headers["www-authenticate"].startswith("Bearer ")
        assert 'resource_metadata="' in res.headers["www-authenticate"]

    def test_revoking_the_device_ends_the_token(self, client, token):
        assert _send(client, token, "ping").status_code == 200
        sessions = client.get("/api/v1/auth/sessions", headers=auth_headers()).json()["sessions"]
        assert [row["device_name"] for row in sessions] == ["Claude Code (MCP)"]
        client.delete(f"/api/v1/auth/sessions/{sessions[0]['id']}", headers=auth_headers())
        assert _send(client, token, "ping").status_code == 401

    @pytest.mark.parametrize("name", ["", "   ", "<b>", "x" * 101])
    def test_bad_names_are_refused(self, client, name):
        assert client.post(f"{URL}/tokens", json={"name": name}, headers=auth_headers()).status_code == 422


class TestOlderClients:
    @pytest.mark.parametrize(
        ("asked", "answered"), [("2025-06-18", "2025-06-18"), ("2025-11-25", "2025-11-25"), ("2024-11-05", "2025-11-25")]
    )
    def test_initialize_agrees_on_a_version(self, client, token, asked, answered):
        result = _send(client, token, "initialize", {"protocolVersion": asked}).json()["result"]
        assert result["protocolVersion"] == answered
        assert result["capabilities"] == {"tools": {}}
        assert result["serverInfo"]["name"] == "stride"

    def test_notifications_are_only_acknowledged(self, client, token):
        message = {"jsonrpc": "2.0", "method": "notifications/initialized"}
        res = client.post(URL, json=message, headers={"Authorization": f"Bearer {token}"})
        assert (res.status_code, res.content) == (202, b"")

    def test_unknown_method(self, client, token):
        res = _send(client, token, "resources/list")
        assert (res.status_code, res.json()["error"]["code"]) == (200, -32601)

    def test_there_is_no_stream_to_open(self, client, token):
        assert client.get(URL, headers={"Authorization": f"Bearer {token}"}).status_code == 405


class TestModernClients:
    def test_discover(self, client, token):
        result = _send_modern(client, token, "server/discover").json()["result"]
        assert result["supportedVersions"][0] == MODERN
        assert result["resultType"] == "complete"
        assert result["_meta"][f"{PREFIX}serverInfo"]["name"] == "stride"

    def test_list_can_be_cached(self, client, token):
        result = _send_modern(client, token, "tools/list").json()["result"]
        assert result["tools"] and result["ttlMs"] > 0 and result["cacheScope"] == "public"

    def test_call(self, client, token):
        result = _send_modern(client, token, "tools/call", {"name": "get_local_time"}).json()["result"]
        assert result["resultType"] == "complete" and not result["isError"]
        assert "ttlMs" not in result

    def test_encoded_name_header(self, client, token):
        encoded = f"=?base64?{base64.b64encode(b'get_local_time').decode()}?="
        res = _send_modern(client, token, "tools/call", {"name": "get_local_time"}, **{"Mcp-Name": encoded})
        assert res.status_code == 200

    @pytest.mark.parametrize("header", ["Mcp-Name", "Mcp-Method", "MCP-Protocol-Version"])
    def test_headers_must_match_the_body(self, client, token, header):
        res = _send_modern(client, token, "tools/call", {"name": "get_local_time"}, **{header: "other"})
        assert (res.status_code, res.json()["error"]["code"]) == (400, -32020)

    def test_unsupported_version_lists_the_supported(self, client, token):
        res = _send_modern(client, token, "tools/list", version="1900-01-01")
        assert (res.status_code, res.json()["error"]["code"]) == (400, -32022)
        assert MODERN in res.json()["error"]["data"]["supported"]

    def test_unknown_method_is_404(self, client, token):
        res = _send_modern(client, token, "initialize")
        assert (res.status_code, res.json()["error"]["code"]) == (404, -32601)


class TestMalformedMessages:
    @pytest.mark.parametrize(
        ("body", "code"),
        [
            ("{", -32700),
            ("[]", -32600),
            ('{"id": 1, "method": "ping"}', -32600),
            ('{"jsonrpc": "2.0", "id": null, "method": "ping"}', -32600),
            ('{"jsonrpc": "2.0", "id": 1, "method": "ping", "params": [1]}', -32600),
        ],
    )
    def test_refused(self, client, token, body, code):
        res = client.post(URL, content=body, headers={"Authorization": f"Bearer {token}"})
        assert (res.status_code, res.json()["error"]["code"]) == (400, code)

    def test_foreign_origin_is_refused(self, client, token):
        assert _send(client, token, "ping", Origin="https://evil.example").status_code == 403


class TestTools:
    def test_catalog(self, client, token):
        tools = {tool["name"]: tool for tool in _send(client, token, "tools/list").json()["result"]["tools"]}
        assert not {"run_workspace_command", "http_request", "browser_navigate", "navigate_page"} & tools.keys()
        assert tools["search_workspace"]["annotations"]["readOnlyHint"]
        assert tools["delete_workspace_record"]["annotations"]["destructiveHint"]
        assert "company*" in tools["create_workspace_record"]["description"]

    def test_every_chosen_tool_exists(self):
        from app.services.mcp.tools import _DESTRUCTIVE_TOOL_NAMES, _EVE_TOOL_NAMES, LOCAL_TIME_TOOL, MCP_TOOLS

        assert {tool["name"] for tool in MCP_TOOLS} == _EVE_TOOL_NAMES | {LOCAL_TIME_TOOL}
        assert _DESTRUCTIVE_TOOL_NAMES <= _EVE_TOOL_NAMES

    def test_records_belong_to_the_user_of_the_token(self, client, token):
        created, failed = _call(client, token, "create_workspace_record", resource="todos", data={"title": "From MCP"})
        assert not failed
        listed = client.get("/api/v1/todos", headers=auth_headers())
        assert "From MCP" in listed.text

        other = _token(client, TEST_USER_2)
        assert _call(client, other, "list_workspace_records", resource="todos")[0]["total"] == 0
        _, refused = _call(
            client, other, "update_workspace_record",
            resource="todos", record_id=created["record"]["id"], changes={"title": "Taken"},
        )
        assert refused

    def test_unknown_and_hidden_tools_cannot_be_called(self, client, token):
        for name in ("nope", "run_workspace_command"):
            error = _send(client, token, "tools/call", {"name": name}).json()["error"]
            assert error["code"] == -32602

    def test_mistakes_are_results_the_model_can_read(self, client, token):
        result, failed = _call(client, token, "create_workspace_record", resource="todos")
        assert failed and "data" in result["error"]
        result, failed = _call(client, token, "create_workspace_record", resource="jobs", data={"company": "Acme"})
        assert failed and "role" in result["error"]

    def test_unexpected_failures_do_not_leak(self, client, token, monkeypatch):
        def explode(*_):
            raise RuntimeError("password=hunter2")

        monkeypatch.setattr("app.services.mcp.tools.dispatch_tool", explode)
        result, failed = _call(client, token, "list_workspaces")
        assert failed and "hunter2" not in result["error"]

    def test_changes_reach_open_tabs(self, client, token, monkeypatch):
        sent = []

        async def record(user_id, payload):
            sent.append((user_id, payload))

        monkeypatch.setattr("app.core.sync.whatsapp_ws_manager.broadcast_to_user", record)
        _call(client, token, "list_workspace_records", resource="todos")
        assert sent == []
        _call(client, token, "create_workspace_record", resource="todos", data={"title": "x"})
        assert [(user, payload["scope"]) for user, payload in sent] == [("user-1", "todos")]

    def test_delete_workspace_undoes_create_workspace(self, client, token):
        result = _send(
            client, token, "tools/call", {"name": "create_workspace", "arguments": {"name": "Temp MCP WS"}}
        ).json()["result"]
        created, failed = json.loads(result["content"][0]["text"]), result["isError"]
        assert not failed
        ws_id = created["workspace"]["id"]

        deleted, failed = _call(client, token, "delete_workspace", workspace_id=ws_id)
        assert not failed and deleted == {"workspace_id": ws_id, "deleted": True}

        missing, failed = _call(client, token, "delete_workspace", workspace_id=ws_id)
        assert failed and "not found" in missing["error"].lower()

    def test_discard_whatsapp_approval_undoes_send_whatsapp_message(self, client, token):
        asked, failed = _call(
            client, token, "send_whatsapp_message", chat_id="15550000001@s.whatsapp.net", content="Temp MCP"
        )
        assert not failed and asked["status"] == "waiting_for_approval" and asked["approval_id"]
        approval_id = asked["approval_id"]

        other = _token(client, TEST_USER_2)
        _, refused = _call(client, other, "discard_whatsapp_approval", approval_id=approval_id)
        assert refused

        discarded, failed = _call(client, token, "discard_whatsapp_approval", approval_id=approval_id)
        assert not failed and discarded == {"approval_id": approval_id, "discarded": True}

        missing, failed = _call(client, token, "discard_whatsapp_approval", approval_id=approval_id)
        assert failed and "not found" in missing["error"].lower()
