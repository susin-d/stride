"""WebRTC ICE server configuration (STUN + optional TURN relay with static or ephemeral HMAC creds)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import time
from typing import Any

from app.core.config import settings

DEFAULT_STUN_SERVERS: list[dict[str, Any]] = [
    {"urls": "stun:stun.l.google.com:19302"},
    {"urls": "stun:stun1.l.google.com:19302"},
]


def _turn_urls() -> list[str]:
    return [u.strip() for u in (settings.turn_urls_raw or "").split(",") if u.strip()]


def build_ice_servers(user_id: str) -> dict[str, Any]:
    """Return RTCIceServer list with STUN defaults plus TURN relay when configured."""
    servers: list[dict[str, Any]] = list(DEFAULT_STUN_SERVERS)
    urls = _turn_urls()
    turn_enabled = False

    if urls:
        if settings.turn_secret:
            # Coturn / TURN REST API ephemeral HMAC-SHA1 credentials
            expires = int(time.time()) + max(60, settings.turn_ttl_seconds)
            username = f"{expires}:{user_id}"
            digest = hmac.new(
                settings.turn_secret.encode("utf-8"),
                username.encode("utf-8"),
                hashlib.sha1,
            ).digest()
            credential = base64.b64encode(digest).decode("ascii")
            servers.append({"urls": urls, "username": username, "credential": credential})
            turn_enabled = True
        elif settings.turn_username and settings.turn_credential:
            servers.append(
                {
                    "urls": urls,
                    "username": settings.turn_username,
                    "credential": settings.turn_credential,
                }
            )
            turn_enabled = True

    return {
        "ice_servers": servers,
        "turn_enabled": turn_enabled,
        "ttl_seconds": settings.turn_ttl_seconds if turn_enabled else 86400,
    }
