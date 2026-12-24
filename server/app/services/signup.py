"""Signing up with a password. The account is made once the emailed code proves that the address is theirs.

The code has to be typed where the sign-up began, next to the token of that sign-up. A link would not do:
the owner of the address could open one from a stranger's sign-up and so confirm the stranger's password.
"""

import logging
import secrets

from app.core.cache import cache_delete, cache_get, cache_increment, cache_set
from app.core.config import settings
from app.core.one_time_code import code_matches, forget_guesses, hash_code, may_guess, new_code
from app.db import SqlClient
from app.repositories.password import hash_password
from app.repositories.users import create_password_user, get_user_by_email
from app.services.email import send_account_exists_email, send_signup_code_email

logger = logging.getLogger(__name__)

CODE_LIFETIME_S = 600
_PURPOSE = "signup"
_PENDING_PREFIX = "signup:pending"
_MAILS_PREFIX = "signup:mails"
_MAX_MAILS = 5
_MAILS_WINDOW_S = 3600


class SignupError(ValueError):
    """The sign-up cannot go on; the text is for the user."""


class SignupUnavailableError(RuntimeError):
    """There is no mail server, so no address can be checked."""


def _pending_key(token: str) -> str:
    return f"{_PENDING_PREFIX}:{token}"


def _send_code(email: str, code: str) -> None:
    if settings.smtp_host:
        send_signup_code_email(email, code)
    else:  # never in production, see start_signup
        logger.warning("No mail server is set up. The sign-up code for %s is %s", email, code)


def start_signup(database: SqlClient, email: str, password: str, name: str | None) -> str:
    """Email a code and return the token to confirm it with.

    The answer is the same when the address has an account: only its owner reads about it, in their inbox.
    """
    if not settings.smtp_host and settings.app_env == "production":
        raise SignupUnavailableError("Signing up by email is not available right now. Continue with Google instead.")
    email = email.lower().strip()
    if cache_increment(f"{_MAILS_PREFIX}:{email}", _MAILS_WINDOW_S) > _MAX_MAILS:
        raise SignupError("Too many codes were requested for this email. Please try again in an hour.")
    password_hash, password_salt = hash_password(password)
    pending = {"email": email, "name": name, "password_hash": password_hash, "password_salt": password_salt}
    if get_user_by_email(database, email):
        send_account_exists_email(email)
    else:
        code = new_code()
        pending["code_hash"] = hash_code(code)
        _send_code(email, code)
    token = secrets.token_urlsafe(24)
    cache_set(_pending_key(token), pending, ttl=CODE_LIFETIME_S)
    return token


def finish_signup(database: SqlClient, token: str, code: str) -> dict:
    """Create the account and return it."""
    pending = cache_get(_pending_key(token))
    if not pending:
        raise SignupError("This sign-up has expired. Please start again.")
    if not may_guess(_PURPOSE, pending["email"]):
        raise SignupError("Too many failed attempts. Please try again in an hour.")
    if not code_matches(code.strip(), pending.get("code_hash")):
        raise SignupError("This code is wrong or has expired.")
    cache_delete(_pending_key(token))
    forget_guesses(_PURPOSE, pending["email"])
    return create_password_user(
        database, pending["email"], pending["password_hash"], pending["password_salt"], pending["name"]
    )
