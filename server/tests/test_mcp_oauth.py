"""End-to-end tests for Stride's MCP OAuth 2.1 endpoints (RFC 9728, RFC 8414, RFC 7591, PKCE, Refresh)."""

import base64
import hashlib
from urllib.parse import parse_qs, urlparse

from app.core.auth import forget_session_checks
from app.repositories import user_sessions as sessions_repo
from tests.support.auth import TEST_USER


def _pkce_pair(verifier: str = "stride-test-pkce-verifier-1234567890abcdef") -> tuple[str, str]:
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return verifier, challenge


def _basic_header(client_id: str, client_secret: str) -> dict[str, str]:
    raw = base64.b64encode(f"{client_id}:{client_secret}".encode("utf-8")).decode("ascii")
    return {"Authorization": f"Basic {raw}"}


def test_mcp_401_advertises_resource_metadata(client):
    resp = client.post(
        "/api/v1/mcp",
        json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        headers={"X-Forwarded-Proto": "https", "X-Forwarded-Host": "api.stride.susindran.in"},
    )
    assert resp.status_code == 401
    www_auth = resp.headers.get("www-authenticate", "")
    assert 'resource_metadata="https://api.stride.susindran.in/.well-known/oauth-protected-resource/api/v1/mcp"' in www_auth


def test_well_known_discovery_endpoints(client):
    headers = {"X-Forwarded-Proto": "https", "X-Forwarded-Host": "api.stride.susindran.in"}

    for path in (
        "/.well-known/oauth-protected-resource",
        "/.well-known/oauth-protected-resource/api/v1/mcp",
    ):
        r = client.get(path, headers=headers)
        assert r.status_code == 200
        body = r.json()
        assert body["resource"] == "https://api.stride.susindran.in/api/v1/mcp"
        assert body["authorization_servers"] == ["https://api.stride.susindran.in"]
        assert "header" in body["bearer_methods_supported"]

    for path in (
        "/.well-known/oauth-authorization-server",
        "/.well-known/openid-configuration",
    ):
        r = client.get(path, headers=headers)
        assert r.status_code == 200
        body = r.json()
        assert body["issuer"] == "https://api.stride.susindran.in"
        assert body["authorization_endpoint"].endswith("/mcp/authorize")
        assert body["token_endpoint"] == "https://api.stride.susindran.in/api/v1/mcp/oauth/token"
        assert body["registration_endpoint"] == "https://api.stride.susindran.in/api/v1/mcp/oauth/register"
        assert "S256" in body["code_challenge_methods_supported"]
        assert "authorization_code" in body["grant_types_supported"]
        assert "refresh_token" in body["grant_types_supported"]


def test_preregistered_oauth_client_full_flow_and_refresh(auth_client, client):
    # 1. Create a pre-registered OAuth client (e.g. for Google Gemini)
    created = auth_client.post(
        "/api/v1/mcp/oauth/clients",
        json={"name": "Google Gemini", "redirect_uris": []},
    )
    assert created.status_code == 201
    app_data = created.json()
    client_id = app_data["client_id"]
    client_secret = app_data["client_secret"]
    assert client_id.startswith("stride_mcp_")
    assert client_secret.startswith("stride_sec_")

    # Listing does not leak client_secret
    listed = auth_client.get("/api/v1/mcp/oauth/clients")
    assert listed.status_code == 200
    assert len(listed.json()) == 1
    assert "client_secret" not in listed.json()[0]

    # 2. Consent preview
    verifier, challenge = _pkce_pair()
    redirect_uri = "https://vertexaisearch.cloud.google.com/oauth-redirect"
    preview = auth_client.get(
        "/api/v1/mcp/oauth/authorize-info",
        params={
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        },
    )
    assert preview.status_code == 200
    assert preview.json()["client_name"] == "Google Gemini"
    assert preview.json()["redirect_origin"] == "https://vertexaisearch.cloud.google.com"

    # 3. Approve consent -> returns redirect_url with ?code=...&state=...
    approved = auth_client.post(
        "/api/v1/mcp/oauth/authorize",
        json={
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "state": "xyz-state-123",
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        },
    )
    assert approved.status_code == 200
    parsed = urlparse(approved.json()["redirect_url"])
    qs = parse_qs(parsed.query)
    assert qs["state"] == ["xyz-state-123"]
    code = qs["code"][0]

    # 4. Exchange code via HTTP Basic auth + form-urlencoded (OAuth 2.1 standard)
    token_resp = client.post(
        "/api/v1/mcp/oauth/token",
        headers=_basic_header(client_id, client_secret),
        data={
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
            "code_verifier": verifier,
        },
    )
    assert token_resp.status_code == 200
    assert token_resp.headers.get("cache-control") == "no-store"
    tokens = token_resp.json()
    assert tokens["token_type"] == "Bearer"
    assert tokens["expires_in"] == 3600
    access_token = tokens["access_token"]
    refresh_token = tokens["refresh_token"]

    # 5. Replaying the authorization code fails
    replay = client.post(
        "/api/v1/mcp/oauth/token",
        headers=_basic_header(client_id, client_secret),
        data={
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
            "code_verifier": verifier,
        },
    )
    assert replay.status_code == 400
    assert replay.json()["error"] == "invalid_grant"

    # 6. Access token works on POST /api/v1/mcp
    mcp_resp = client.post(
        "/api/v1/mcp",
        headers={"Authorization": f"Bearer {access_token}"},
        json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-11-25"}},
    )
    assert mcp_resp.status_code == 200
    assert mcp_resp.json()["result"]["serverInfo"]["name"] == "stride"

    # 7. Refresh token issues a fresh working access token
    refreshed = client.post(
        "/api/v1/mcp/oauth/token",
        data={
            "grant_type": "refresh_token",
            "client_id": client_id,
            "client_secret": client_secret,
            "refresh_token": refresh_token,
        },
    )
    assert refreshed.status_code == 200
    new_access = refreshed.json()["access_token"]
    mcp_resp2 = client.post(
        "/api/v1/mcp",
        headers={"Authorization": f"Bearer {new_access}"},
        json={"jsonrpc": "2.0", "id": 2, "method": "ping", "params": {}},
    )
    assert mcp_resp2.status_code == 200

    # 8. Revoking the user session invalidates both access and refresh tokens
    sessions = sessions_repo.list_sessions(TEST_USER["uid"])
    assert any(s["device_id"] == "mcp" for s in sessions)
    for s in sessions:
        if s["device_id"] == "mcp":
            sessions_repo.revoke_session(TEST_USER["uid"], s["id"])
    forget_session_checks()

    revoked_mcp = client.post(
        "/api/v1/mcp",
        headers={"Authorization": f"Bearer {new_access}"},
        json={"jsonrpc": "2.0", "id": 3, "method": "ping", "params": {}},
    )
    assert revoked_mcp.status_code == 401

    revoked_refresh = client.post(
        "/api/v1/mcp/oauth/token",
        headers=_basic_header(client_id, client_secret),
        data={"grant_type": "refresh_token", "refresh_token": refreshed.json()["refresh_token"]},
    )
    assert revoked_refresh.status_code == 400
    assert revoked_refresh.json()["error"] == "invalid_grant"

    # 9. Deleting the OAuth client revokes it
    deleted = auth_client.delete(f"/api/v1/mcp/oauth/clients/{app_data['id']}")
    assert deleted.status_code == 204
    assert auth_client.get("/api/v1/mcp/oauth/clients").json() == []


def test_dynamic_client_registration_and_pkce_security(auth_client, client):
    # RFC 7591 public client registration
    reg = client.post(
        "/api/v1/mcp/oauth/register",
        json={
            "client_name": "Dynamic MCP Client",
            "redirect_uris": ["http://localhost:8765/callback"],
            "token_endpoint_auth_method": "none",
        },
    )
    assert reg.status_code == 201
    client_id = reg.json()["client_id"]
    assert "client_secret" not in reg.json()

    # Public client without PKCE is rejected
    no_pkce = auth_client.post(
        "/api/v1/mcp/oauth/authorize",
        json={
            "client_id": client_id,
            "redirect_uri": "http://localhost:8765/callback",
            "response_type": "code",
        },
    )
    assert no_pkce.status_code == 400

    # Unregistered redirect_uri is rejected
    verifier, challenge = _pkce_pair("another-verifier-for-dcr-test-0987654321")
    bad_uri = auth_client.post(
        "/api/v1/mcp/oauth/authorize",
        json={
            "client_id": client_id,
            "redirect_uri": "https://evil.example/cb",
            "response_type": "code",
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        },
    )
    assert bad_uri.status_code == 400

    # Valid DCR authorize + wrong PKCE verifier fails
    ok = auth_client.post(
        "/api/v1/mcp/oauth/authorize",
        json={
            "client_id": client_id,
            "redirect_uri": "http://localhost:8765/callback",
            "response_type": "code",
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        },
    )
    assert ok.status_code == 200
    code = parse_qs(urlparse(ok.json()["redirect_url"]).query)["code"][0]

    wrong_pkce = client.post(
        "/api/v1/mcp/oauth/token",
        data={
            "grant_type": "authorization_code",
            "client_id": client_id,
            "code": code,
            "redirect_uri": "http://localhost:8765/callback",
            "code_verifier": "wrong-verifier",
        },
    )
    assert wrong_pkce.status_code == 400
    assert wrong_pkce.json()["error"] == "invalid_grant"


def test_legacy_static_bearer_token_still_works(auth_client, client):
    created = auth_client.post("/api/v1/mcp/tokens", json={"name": "Claude Code"})
    assert created.status_code == 201
    token = created.json()["token"]

    resp = client.post(
        "/api/v1/mcp",
        headers={"Authorization": f"Bearer {token}"},
        json={"jsonrpc": "2.0", "id": 1, "method": "ping", "params": {}},
    )
    assert resp.status_code == 200
