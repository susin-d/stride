"""Password recovery: forgot-password, verify-reset-code, and reset-password.

The email holds a 6-digit code and a link. Typing the code gives a token for ``/reset-password``; the
token in the link works there directly. Either way the request can be used once, and a newer request
replaces it.
"""

import logging
import secrets

from fastapi import APIRouter, BackgroundTasks, Depends
from itsdangerous import BadSignature, SignatureExpired
from pydantic import BaseModel, EmailStr

from app.api.routes.auth._shared import state_serializer
from app.core.auth import forget_session_checks
from app.core.cache import cache_delete, cache_get, cache_set
from app.core.errors import bad_request, not_found
from app.core.one_time_code import code_matches, forget_guesses, hash_code, may_guess, new_code
from app.db import SqlClient
from app.core.dependencies import resolve_db_client
from app.repositories.user_sessions import revoke_all_sessions
from app.repositories.users import get_user_by_email, reset_user_password
from app.services.email import EmailDeliveryError, send_password_reset_email

router = APIRouter(prefix="/auth")

logger = logging.getLogger(__name__)

_REQUEST_TTL_S = 600
_REQUEST_PREFIX = "pwdreset:otp"
_VERIFIED_PREFIX = "pwdreset:verified"
_PURPOSE = "pwdreset"
_MIN_PASSWORD_LENGTH = 8

_LINK_ACTION = "reset_password"
_VERIFIED_ACTION = "reset_password_verified"

# One text for every reason, also when there is no account: the differences would tell who has one
_CODE_REFUSED = "This code is wrong or has expired. Check your email, or request a new code."
_RESET_EXPIRED = "This password reset session has expired or was already used. Please request a new code."


def _request_key(uid: str) -> str:
    return f"{_REQUEST_PREFIX}:{uid}"


def _verified_key(jti: str) -> str:
    return f"{_VERIFIED_PREFIX}:{jti}"


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class VerifyResetCodeRequest(BaseModel):
    email: EmailStr
    code: str
    token: str | None = None


class ResetPasswordRequest(BaseModel):
    token: str
    password: str


def _send_reset(user_record: dict) -> None:
    # Only a hash of the code is kept, and the token in the link never contains the code.
    otp_code = new_code()
    jti = secrets.token_urlsafe(16)
    token = state_serializer().dumps({
        "uid": user_record["uid"],
        "email": user_record["email"],
        "action": _LINK_ACTION,
        "jti": jti,
    })
    cache_set(_request_key(user_record["uid"]), {"hash": hash_code(otp_code), "jti": jti}, ttl=_REQUEST_TTL_S)
    try:
        send_password_reset_email(user_record["email"], token, otp_code)
    except EmailDeliveryError as exc:
        logger.warning("Password reset email for user %s could not be delivered: %s", user_record["uid"], exc)


@router.post("/forgot-password")
def forgot_password(
    payload: ForgotPasswordRequest,
    background: BackgroundTasks,
    database: SqlClient = Depends(resolve_db_client),
):
    user_record = get_user_by_email(database, payload.email)
    if user_record:
        # After the answer: waiting for the mail server would tell that there is an account
        background.add_task(_send_reset, user_record)
    return {
        "message": "If an account exists with that email, a password reset code has been sent via email.",
    }


def _is_link_of_request(token: str, uid: str, request_jti: str) -> bool:
    """A client that has the token from the link sends it along; it must belong to the same request."""
    try:
        data = state_serializer().loads(token, max_age=_REQUEST_TTL_S)
    except BadSignature:  # includes expired ones
        return False
    return data.get("action") == _LINK_ACTION and data.get("uid") == uid and data.get("jti") == request_jti


@router.post("/verify-reset-code")
def verify_reset_code(
    payload: VerifyResetCodeRequest,
    database: SqlClient = Depends(resolve_db_client),
):
    code = payload.code.strip()
    if len(code) != 6 or not code.isdigit():
        raise bad_request("Verification code must be a 6-digit number.")
    if not may_guess(_PURPOSE, payload.email):
        raise bad_request("Too many failed attempts. Please try again in an hour, or use the link in the email.")

    user_record = get_user_by_email(database, payload.email)
    request = cache_get(_request_key(user_record["uid"])) if user_record else None
    if not request or not code_matches(code, request["hash"]):
        raise bad_request(_CODE_REFUSED)
    uid = user_record["uid"]
    if payload.token and not _is_link_of_request(payload.token, uid, request["jti"]):
        raise bad_request(_CODE_REFUSED)

    cache_delete(_request_key(uid))
    forget_guesses(_PURPOSE, payload.email)
    jti = secrets.token_urlsafe(16)
    cache_set(_verified_key(jti), {"uid": uid}, ttl=_REQUEST_TTL_S)
    return {
        "message": "Verification code successfully verified.",
        "reset_token": state_serializer().dumps({
            "uid": uid,
            "email": user_record["email"],
            "action": _VERIFIED_ACTION,
            "jti": jti,
        }),
    }


def _use_reset_token(token: str) -> str:
    """The account the token may reset. The token is used up afterwards."""
    try:
        data = state_serializer().loads(token, max_age=_REQUEST_TTL_S)
    except SignatureExpired:
        raise bad_request("This password reset session has expired. Please request a new code.") from None
    except BadSignature:
        raise bad_request("Invalid reset session token.") from None

    action, uid, jti = data.get("action"), data.get("uid"), data.get("jti")
    if action not in (_LINK_ACTION, _VERIFIED_ACTION) or not uid or not jti:
        raise bad_request("Invalid reset token payload.")
    if action == _LINK_ACTION:
        key = _request_key(uid)
        usable = (cache_get(key) or {}).get("jti") == jti
    else:
        key = _verified_key(jti)
        usable = (cache_get(key) or {}).get("uid") == uid
    if not usable:
        raise bad_request(_RESET_EXPIRED)
    cache_delete(key)
    return uid


@router.post("/reset-password")
def reset_password(
    payload: ResetPasswordRequest,
    database: SqlClient = Depends(resolve_db_client),
):
    if len(payload.password) < _MIN_PASSWORD_LENGTH:
        raise bad_request(f"Password must be at least {_MIN_PASSWORD_LENGTH} characters long.")
    uid = _use_reset_token(payload.token)
    if not reset_user_password(database, uid, payload.password):
        raise not_found("User record not found.")
    # Whoever knew the old password must not stay logged in
    revoke_all_sessions(uid)
    forget_session_checks()
    return {"message": "Your password has been reset successfully. You can now log in with your new password."}
