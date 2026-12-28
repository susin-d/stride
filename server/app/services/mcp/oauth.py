"""OAuth 2.1 authorization server logic for Stride's MCP endpoint.

Implements RFC 9728 (Protected Resource Metadata), RFC 8414 (Authorization Server Metadata),
RFC 7591 (Dynamic Client Registration), and OAuth 2.1 Authorization Code + PKCE (S256) + Refresh Tokens.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from app.core.auth import create_mcp_oauth_tokens, refresh_mcp_oauth_tokens
from app.core.config import settings
from app.repositories import mcp_oauth as repo

DEFAULT_SCOPE = "mcp:tools"
AUTH_CODE_LIFETIME = timedelta(minutes=5)
_LOOPBACK_HOSTS = {"localhost", "127.0.0.1", "::1"}


class OAuthError(Exception):
    """RFC 6749 error payload + HTTP status."""

    def __init__(self, error: str, description: str, status: int = 400):
        super().__init__(description)
        self.error = error
        self.description = description
        self.status = status

    def to_body(self) -> dict[str, str]:
        return {"error": self.error, "error_description": self.description}


def _sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _verify_pkce_s256(verifier: str, challenge: str) -> bool:
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    expected = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return hmac.compare_digest(expected, challenge)


def _validate_redirect_uri(uri: str) -> str:
    cleaned = uri.strip()
    parsed = urlparse(cleaned)
    if parsed.fragment:
        raise OAuthError("invalid_request", "redirect_uri must not contain a fragment.")
    if parsed.scheme == "https" and parsed.netloc:
        return cleaned
    if parsed.scheme == "http" and parsed.hostname in _LOOPBACK_HOSTS:
        return cleaned
    raise OAuthError("invalid_request", "redirect_uri must use https:// (or http://localhost for local development).")


def _redirect_uri_allowed(client: dict[str, Any], redirect_uri: str) -> str:
    validated = _validate_redirect_uri(redirect_uri)
    registered: list[str] = client.get("redirect_uris") or []
    if registered and validated not in registered:
        raise OAuthError("invalid_request", "redirect_uri is not registered for this client.")
    return validated


def _append_query(url: str, params: dict[str, str]) -> str:
    parsed = urlparse(url)
    existing = dict(parse_qsl(parsed.query, keep_blank_values=True))
    existing.update({k: v for k, v in params.items() if v is not None})
    return urlunparse(parsed._replace(query=urlencode(existing)))


def _authenticate_client(client: dict[str, Any], client_secret: str | None) -> None:
    expected_hash = client.get("client_secret_hash")
    if expected_hash is None:
        return  # public client (uses PKCE)
    if not client_secret or not hmac.compare_digest(expected_hash, _sha256_hex(client_secret)):
        raise OAuthError("invalid_client", "Invalid client credentials.", status=401)


def protected_resource_metadata(api_origin: str) -> dict[str, Any]:
    base = api_origin.rstrip("/")
    return {
        "resource": f"{base}{settings.api_v1_prefix}/mcp",
        "authorization_servers": [base],
        "bearer_methods_supported": ["header"],
        "scopes_supported": [DEFAULT_SCOPE],
    }


def authorization_server_metadata(api_origin: str, frontend_origin: str | None = None) -> dict[str, Any]:
    api_base = api_origin.rstrip("/")
    web_base = (frontend_origin or settings.frontend_url).rstrip("/")
    oauth_prefix = f"{api_base}{settings.api_v1_prefix}/mcp/oauth"
    return {
        "issuer": api_base,
        "authorization_endpoint": f"{web_base}/mcp/authorize",
        "token_endpoint": f"{oauth_prefix}/token",
        "registration_endpoint": f"{oauth_prefix}/register",
        "response_types_supported": ["code"],
        "grant_types_supported": ["authorization_code", "refresh_token"],
        "token_endpoint_auth_methods_supported": ["client_secret_post", "client_secret_basic", "none"],
        "code_challenge_methods_supported": ["S256"],
        "scopes_supported": [DEFAULT_SCOPE],
    }


def create_user_oauth_client(
    user_id: str,
    name: str,
    redirect_uris: list[str] | None = None,
) -> dict[str, Any]:
    cleaned_uris = [_validate_redirect_uri(uri) for uri in (redirect_uris or []) if uri.strip()]
    client_id = f"stride_mcp_{secrets.token_urlsafe(18)}"
    client_secret = f"stride_sec_{secrets.token_urlsafe(32)}"
    record = repo.create_client(
        user_id=user_id,
        name=name.strip(),
        client_id=client_id,
        client_secret_hash=_sha256_hex(client_secret),
        redirect_uris=cleaned_uris,
        is_dynamic=False,
    )
    return {
        "id": record["id"],
        "name": record["name"],
        "client_id": record["client_id"],
        "client_secret": client_secret,
        "redirect_uris": record["redirect_uris"],
        "created_at": record["created_at"],
    }


def list_user_oauth_clients(user_id: str) -> list[dict[str, Any]]:
    return [
        {
            "id": row["id"],
            "name": row["name"],
            "client_id": row["client_id"],
            "redirect_uris": row["redirect_uris"],
            "created_at": row["created_at"],
        }
        for row in repo.list_user_clients(user_id)
    ]


def revoke_user_oauth_client(user_id: str, record_id: str) -> bool:
    return repo.revoke_user_client(user_id, record_id)


def register_dynamic_client(
    *,
    client_name: str | None,
    redirect_uris: list[str],
    token_endpoint_auth_method: str | None = None,
) -> dict[str, Any]:
    if not redirect_uris:
        raise OAuthError("invalid_client_metadata", "At least one redirect_uri is required.")
    cleaned_uris = [_validate_redirect_uri(uri) for uri in redirect_uris]
    name = (client_name or "MCP Client").strip()[:120] or "MCP Client"
    auth_method = (token_endpoint_auth_method or "none").strip()
    if auth_method not in {"none", "client_secret_post", "client_secret_basic"}:
        raise OAuthError("invalid_client_metadata", f"Unsupported token_endpoint_auth_method: {auth_method}")

    client_id = f"stride_dyn_{secrets.token_urlsafe(18)}"
    client_secret: str | None = None
    secret_hash: str | None = None
    if auth_method != "none":
        client_secret = f"stride_sec_{secrets.token_urlsafe(32)}"
        secret_hash = _sha256_hex(client_secret)

    record = repo.create_client(
        user_id=None,
        name=name,
        client_id=client_id,
        client_secret_hash=secret_hash,
        redirect_uris=cleaned_uris,
        is_dynamic=True,
    )
    response: dict[str, Any] = {
        "client_id": record["client_id"],
        "client_name": record["name"],
        "redirect_uris": record["redirect_uris"],
        "grant_types": ["authorization_code", "refresh_token"],
        "response_types": ["code"],
        "token_endpoint_auth_method": auth_method,
        "client_id_issued_at": int(record["created_at"].timestamp()),
    }
    if client_secret is not None:
        response["client_secret"] = client_secret
        response["client_secret_expires_at"] = 0
    return response


def inspect_authorize_request(
    *,
    client_id: str,
    redirect_uri: str,
    response_type: str,
    scope: str | None = None,
    code_challenge: str | None = None,
    code_challenge_method: str | None = None,
) -> dict[str, Any]:
    if response_type != "code":
        raise OAuthError("unsupported_response_type", "Only response_type=code is supported.")
    client = repo.get_active_client(client_id)
    if client is None:
        raise OAuthError("invalid_client", "Unknown or revoked client_id.")
    validated_uri = _redirect_uri_allowed(client, redirect_uri)
    if code_challenge_method and code_challenge_method != "S256":
        raise OAuthError("invalid_request", "Only code_challenge_method=S256 is supported.")
    if client.get("client_secret_hash") is None and not code_challenge:
        raise OAuthError("invalid_request", "Public clients must use PKCE (code_challenge with S256).")

    parsed = urlparse(validated_uri)
    return {
        "client_id": client["client_id"],
        "client_name": client["name"],
        "redirect_uri": validated_uri,
        "redirect_origin": f"{parsed.scheme}://{parsed.netloc}",
        "scope": (scope or DEFAULT_SCOPE).strip() or DEFAULT_SCOPE,
    }


def approve_authorization(
    *,
    user_id: str,
    client_id: str,
    redirect_uri: str,
    response_type: str = "code",
    scope: str | None = None,
    state: str | None = None,
    resource: str | None = None,
    code_challenge: str | None = None,
    code_challenge_method: str | None = None,
) -> str:
    info = inspect_authorize_request(
        client_id=client_id,
        redirect_uri=redirect_uri,
        response_type=response_type,
        scope=scope,
        code_challenge=code_challenge,
        code_challenge_method=code_challenge_method,
    )
    code = secrets.token_urlsafe(32)
    repo.save_auth_code(
        code_hash=_sha256_hex(code),
        client_id=info["client_id"],
        user_id=user_id,
        redirect_uri=info["redirect_uri"],
        scope=info["scope"],
        resource=resource.strip() if resource else None,
        code_challenge=code_challenge.strip() if code_challenge else None,
        code_challenge_method="S256" if code_challenge else None,
        expires_at=datetime.now(timezone.utc) + AUTH_CODE_LIFETIME,
    )
    params: dict[str, str] = {"code": code}
    if state:
        params["state"] = state
    return _append_query(info["redirect_uri"], params)


def exchange_authorization_code(
    *,
    client_id: str,
    client_secret: str | None,
    code: str,
    redirect_uri: str,
    code_verifier: str | None = None,
    ip_address: str | None = None,
) -> dict[str, Any]:
    client = repo.get_active_client(client_id)
    if client is None:
        raise OAuthError("invalid_client", "Unknown or revoked client_id.", status=401)
    _authenticate_client(client, client_secret)

    stored = repo.consume_auth_code(_sha256_hex(code))
    if stored is None or stored["client_id"] != client_id:
        raise OAuthError("invalid_grant", "Authorization code is invalid, expired, or already used.")
    if stored["redirect_uri"] != redirect_uri:
        raise OAuthError("invalid_grant", "redirect_uri does not match the authorization request.")
    if stored["code_challenge"]:
        if not code_verifier or not _verify_pkce_s256(code_verifier, stored["code_challenge"]):
            raise OAuthError("invalid_grant", "PKCE code_verifier verification failed.")

    access_token, refresh_token, expires_in = create_mcp_oauth_tokens(
        user_id=stored["user_id"],
        client_name=client["name"],
        client_id=client_id,
        ip_address=ip_address,
    )
    return {
        "access_token": access_token,
        "token_type": "Bearer",
        "expires_in": expires_in,
        "refresh_token": refresh_token,
        "scope": stored["scope"],
    }


def exchange_refresh_token(
    *,
    client_id: str,
    client_secret: str | None,
    refresh_token: str,
) -> dict[str, Any]:
    client = repo.get_active_client(client_id)
    if client is None:
        raise OAuthError("invalid_client", "Unknown or revoked client_id.", status=401)
    _authenticate_client(client, client_secret)

    refreshed = refresh_mcp_oauth_tokens(refresh_token, client_id)
    if refreshed is None:
        raise OAuthError("invalid_grant", "Refresh token is invalid, expired, or revoked.")
    access_token, next_refresh, expires_in = refreshed
    return {
        "access_token": access_token,
        "token_type": "Bearer",
        "expires_in": expires_in,
        "refresh_token": next_refresh,
        "scope": DEFAULT_SCOPE,
    }
