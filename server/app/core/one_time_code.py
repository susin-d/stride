"""6-digit codes that are sent by email. Only their hash is kept, and guesses are limited per address."""

import hashlib
import hmac
import secrets

from app.core.cache import cache_delete, cache_increment

_MAX_GUESSES = 10
_GUESS_WINDOW_S = 3600


def new_code() -> str:
    return str(secrets.randbelow(900000) + 100000)


def hash_code(code: str) -> str:
    return hashlib.sha256(code.encode()).hexdigest()


def _guess_key(purpose: str, email: str) -> str:
    return f"code-guesses:{purpose}:{email.lower().strip()}"


def may_guess(purpose: str, email: str) -> bool:
    """Count one guess. Call it before comparing, so guesses sent at the same time are counted too.

    Guesses count per address and not per code: otherwise asking for new codes allows more of them.
    Addresses without an account count as well, or the limit would tell which ones have one.
    """
    return cache_increment(_guess_key(purpose, email), _GUESS_WINDOW_S) <= _MAX_GUESSES


def forget_guesses(purpose: str, email: str) -> None:
    cache_delete(_guess_key(purpose, email))


def code_matches(code: str, code_hash: str | None) -> bool:
    return code_hash is not None and hmac.compare_digest(code_hash, hash_code(code))
