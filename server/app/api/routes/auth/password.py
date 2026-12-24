"""Password recovery: forgot-password, verify-reset-code, and reset-password.

The email holds a 6-digit code and a link. Typing the code gives a token for ``/reset-password``; the
token in the link works there directly. Either way the request can be used once, and a newer request
replaces it.
"""

import hashlib
import hmac
import logging
import secrets

from fastapi import APIRouter, Depends
from itsdangerous import BadSignature, SignatureExpired
from pydantic import BaseModel, EmailStr

from app.api.routes.auth._shared import state_serializer
from app.core.auth import forget_session_checks
from app.core.cache import cache_delete, cache_get, cache_increment, cache_set
from app.core.errors import bad_request, not_found
from app.db import SqlClient, get_db_client
from app.repositories.user_sessions import revoke_all_sessions
from app.repositories.users import get_user_by_email, update_user_password
from app.services.email import EmailDeliveryError, send_password_reset_email

router = APIRouter(prefix="/auth")

logger = logging.getLogger(__name__)

_REQUEST_TTL_S = 600
_REQUEST_PREFIX = "pwdreset:otp"
_VERIFIED_PREFIX = "pwdreset:verified"
# Guesses are counted per account and not per code: otherwise asking for new codes allows more of them.
_MAX_GUESSES = 10
_GUESS_WINDOW_S = 3600
_GUESS_PREFIX = "pwdreset:guesses"
_MIN_PASSWORD_LENGTH = 8

_LINK_ACTION = "reset_password"
_VERIFIED_ACTION = "reset_password_verified"

_CODE_EXPIRED = "Verification code has expired. Please request a new code."
_RESET_EXPIRED = "This password reset session has expired or was already used. Please request a new code."


def _request_key(uid: str) -> str:
    return f"{_REQUEST_PREFIX}:{uid}"


def _verified_key(jti: str) -> str:
    return f"{_VERIFIED_PREFIX}:{jti}"


def _guess_key(uid: str) -> str:
    return f"{_GUESS_PREFIX}:{uid}"


def _hash_otp(otp: str) -> str:
    return hashlib.sha256(otp.encode()).hexdigest()


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class VerifyResetCodeRequest(BaseModel):
    email: EmailStr
    code: str
    token: str | None = None


class ResetPasswordRequest(BaseModel):
    token: str
    password: str


@router.post("/forgot-password")
def forgot_password(
    payload: ForgotPasswordRequest,
    database: SqlClient = Depends(get_db_client),
):
    user_record = get_user_by_email(database, payload.email)
    if user_record:
        # Only a hash of the code is kept, and the token in the link never contains the code.
        otp_code = str(secrets.randbelow(900000) + 100000)
        jti = secrets.token_urlsafe(16)
        token = state_serializer().dumps({
            "uid": user_record["uid"],
            "email": user_record["email"],
            "action": _LINK_ACTION,
            "jti": jti,
        })
        cache_set(_request_key(user_record["uid"]), {"hash": _hash_otp(otp_code), "jti": jti}, ttl=_REQUEST_TTL_S)
        try:
            send_password_reset_email(user_record["email"], token, otp_code)
        except EmailDeliveryError as exc:
            logger.warning("Password reset email for user %s could not be delivered: %s", user_record["uid"], exc)

    return {
        "message": "If an account exists with that email, a password reset code has been sent via email.",
    }


def _check_link_token(token: str, uid: str, request_jti: str) -> None:
    """A client that has the token from the link sends it along; it must belong to the same request."""
    try:
        data = state_serializer().loads(token, max_age=_REQUEST_TTL_S)
    except SignatureExpired:
        raise bad_request(_CODE_EXPIRED) from None
    except BadSignature:
        raise bad_request("Invalid verification session token.") from None
    if data.get("action") != _LINK_ACTION or data.get("uid") != uid:
        raise bad_request("Invalid verification session token.")
    if data.get("jti") != request_jti:
        raise bad_request(_CODE_EXPIRED)


@router.post("/verify-reset-code")
def verify_reset_code(
    payload: VerifyResetCodeRequest,
    database: SqlClient = Depends(get_db_client),
):
    code = payload.code.strip()
    if len(code) != 6 or not code.isdigit():
        raise bad_request("Verification code must be a 6-digit number.")

    user_record = get_user_by_email(database, payload.email)
    if not user_record:
        raise not_found("No account found with that email address.")
    uid = user_record["uid"]

    request = cache_get(_request_key(uid))
    if not request:
        raise bad_request(_CODE_EXPIRED)
    if payload.token:
        _check_link_token(payload.token, uid, request["jti"])
    # Counted before the comparison, so guesses sent at the same time are counted too
    if cache_increment(_guess_key(uid), _GUESS_WINDOW_S) > _MAX_GUESSES:
        raise bad_request("Too many failed attempts. Please try again in an hour, or use the link in the email.")
    if not hmac.compare_digest(request["hash"], _hash_otp(code)):
        raise bad_request("Invalid verification code. Please check your email and try again.")

    cache_delete(_request_key(uid))
    cache_delete(_guess_key(uid))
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
    database: SqlClient = Depends(get_db_client),
):
    if len(payload.password) < _MIN_PASSWORD_LENGTH:
        raise bad_request(f"Password must be at least {_MIN_PASSWORD_LENGTH} characters long.")
    uid = _use_reset_token(payload.token)
    if not update_user_password(database, uid, payload.password):
        raise not_found("User record not found.")
    # Whoever knew the old password must not stay logged in
    revoke_all_sessions(uid)
    forget_session_checks()
    return {"message": "Your password has been reset successfully. You can now log in with your new password."}
