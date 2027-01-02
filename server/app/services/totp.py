"""Pure-Python RFC 6238 TOTP two-factor authentication and backup codes."""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import struct
import time
from typing import Any
from urllib.parse import quote

from cryptography.fernet import Fernet

from app.core.config import settings
from app.db import SqlClient
from app.repositories import settings as settings_repo

_SECURITY_2FA_CATEGORY = "security_2fa"


def _fernet() -> Fernet:
    key = base64.urlsafe_b64encode(
        hashlib.sha256((settings.auth_secret_key or "stride-dev-2fa").encode("utf-8")).digest()
    )
    return Fernet(key)


def _encrypt_secret(secret: str) -> str:
    return _fernet().encrypt(secret.encode("utf-8")).decode("ascii")


def _decrypt_secret(token: str) -> str:
    return _fernet().decrypt(token.encode("ascii")).decode("utf-8")


def generate_totp_secret() -> str:
    """Generate a 160-bit base32 secret (no padding)."""
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def _decode_base32(secret: str) -> bytes:
    cleaned = secret.strip().replace(" ", "").upper()
    pad = (-len(cleaned)) % 8
    return base64.b32decode(cleaned + ("=" * pad))


def generate_totp_code(
    secret: str, *, timestamp: int | None = None, step: int = 30, digits: int = 6
) -> str:
    """Compute an RFC 6238 TOTP code using HMAC-SHA1."""
    key = _decode_base32(secret)
    counter = int((timestamp if timestamp is not None else time.time()) // step)
    msg = struct.pack(">Q", counter)
    digest = hmac.new(key, msg, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code_int = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return str(code_int % (10**digits)).zfill(digits)


def verify_totp_code(
    secret: str, code: str, *, timestamp: int | None = None, step: int = 30, window: int = 1
) -> bool:
    """Verify a 6-digit TOTP code allowing ±``window`` time steps."""
    cleaned = "".join(ch for ch in (code or "") if ch.isdigit())
    if len(cleaned) != 6:
        return False
    now = int(timestamp if timestamp is not None else time.time())
    for delta in range(-window, window + 1):
        expected = generate_totp_code(secret, timestamp=now + delta * step, step=step)
        if hmac.compare_digest(cleaned, expected):
            return True
    return False


def build_otpauth_uri(secret: str, email: str, issuer: str = "Stride") -> str:
    label = quote(f"{issuer}:{email}")
    return f"otpauth://totp/{label}?secret={secret}&issuer={quote(issuer)}&algorithm=SHA1&digits=6&period=30"


def _hash_backup_code(code: str) -> str:
    normalized = code.strip().upper().replace("-", "")
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def generate_backup_codes(count: int = 8) -> list[str]:
    return [f"{secrets.token_hex(2).upper()}-{secrets.token_hex(2).upper()}" for _ in range(count)]


def get_2fa_status(database: SqlClient, user_id: str) -> dict[str, Any]:
    saved = settings_repo.load_setting(database, user_id, _SECURITY_2FA_CATEGORY) or {}
    return {
        "enabled": bool(saved.get("enabled")),
        "backup_codes_remaining": len(saved.get("backup_hashes") or []),
    }


def begin_2fa_setup(database: SqlClient, user_id: str, email: str) -> dict[str, Any]:
    secret = generate_totp_secret()
    saved = settings_repo.load_setting(database, user_id, _SECURITY_2FA_CATEGORY) or {}
    settings_repo.save_setting(
        database,
        user_id,
        _SECURITY_2FA_CATEGORY,
        {**saved, "pending_secret": _encrypt_secret(secret)},
        replace=True,
    )
    return {
        "secret": secret,
        "otpauth_uri": build_otpauth_uri(secret, email),
    }


def enable_2fa(database: SqlClient, user_id: str, code: str) -> list[str] | None:
    saved = settings_repo.load_setting(database, user_id, _SECURITY_2FA_CATEGORY) or {}
    enc_pending = saved.get("pending_secret")
    if not enc_pending:
        return None
    secret = _decrypt_secret(enc_pending)
    if not verify_totp_code(secret, code):
        return None
    backup_codes = generate_backup_codes()
    settings_repo.save_setting(
        database,
        user_id,
        _SECURITY_2FA_CATEGORY,
        {
            "enabled": True,
            "secret": _encrypt_secret(secret),
            "backup_hashes": [_hash_backup_code(c) for c in backup_codes],
        },
        replace=True,
    )
    return backup_codes


def verify_2fa_challenge(database: SqlClient, user_id: str, code: str) -> bool:
    saved = settings_repo.load_setting(database, user_id, _SECURITY_2FA_CATEGORY) or {}
    if not saved.get("enabled") or not saved.get("secret"):
        return False
    secret = _decrypt_secret(saved["secret"])
    if verify_totp_code(secret, code):
        return True
    # Check one-time backup codes
    candidate_hash = _hash_backup_code(code)
    hashes: list[str] = list(saved.get("backup_hashes") or [])
    for idx, stored in enumerate(hashes):
        if hmac.compare_digest(candidate_hash, stored):
            hashes.pop(idx)
            settings_repo.save_setting(
                database,
                user_id,
                _SECURITY_2FA_CATEGORY,
                {**saved, "backup_hashes": hashes},
                replace=True,
            )
            return True
    return False


def disable_2fa(database: SqlClient, user_id: str, code: str) -> bool:
    if not verify_2fa_challenge(database, user_id, code):
        return False
    settings_repo.save_setting(
        database,
        user_id,
        _SECURITY_2FA_CATEGORY,
        {"enabled": False, "secret": None, "backup_hashes": []},
        replace=True,
    )
    return True
