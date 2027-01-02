"""Email/password credential authentication: signup (in two steps, see ``services/signup.py``) and login."""

import logging
import uuid

from fastapi import APIRouter, Depends, Header, Request
from app.db import SqlClient
from app.core.dependencies import resolve_db_client
from pydantic import BaseModel, EmailStr

from app.api.routes.auth._shared import _send_welcome_email_best_effort
from app.core.auth import create_session_token
from app.core.errors import bad_gateway, bad_request, internal, service_unavailable, unauthorized
from app.repositories.password import hash_password, needs_rehash, verify_password
from app.repositories.users import get_user_by_email, update_user
from app.services.email import EmailDeliveryError
from app.services.signup import SignupUnavailableError, finish_signup, start_signup

router = APIRouter(prefix="/auth")
logger = logging.getLogger(__name__)


class SignupRequest(BaseModel):
    email: EmailStr
    password: str
    name: str | None = None


class VerifySignupRequest(BaseModel):
    token: str
    code: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


@router.post("/signup")
def signup(payload: SignupRequest, database: SqlClient = Depends(resolve_db_client)):
    """Emails a code. There is no account until ``/signup/verify`` gets it."""
    try:
        token = start_signup(database, payload.email, payload.password, payload.name)
    except SignupUnavailableError as exc:
        raise service_unavailable(str(exc)) from None
    except EmailDeliveryError as exc:
        logger.warning("Sign-up email could not be delivered: %s", exc)
        raise bad_gateway("The email with your code could not be sent. Please try again later.") from None
    except ValueError as exc:
        raise bad_request(str(exc)) from None
    return {"signup_token": token, "message": "We sent a 6-digit code to your email address."}


@router.post("/signup/verify")
def verify_signup(
    payload: VerifySignupRequest,
    request: Request,
    database: SqlClient = Depends(resolve_db_client),
    x_device_id: str | None = Header(default=None, alias="X-Device-Id"),
    x_device_name: str | None = Header(default=None, alias="X-Device-Name"),
):
    try:
        user_record = finish_signup(database, payload.token, payload.code)
    except ValueError as exc:
        raise bad_request(str(exc)) from None

    _send_welcome_email_best_effort(
        to_email=user_record["email"],
        user_name=user_record["display_name"],
    )

    device_id = (x_device_id or uuid.uuid4().hex)[:64]
    ua = request.headers.get("user-agent")
    ip = request.client.host if request.client else None
    token = create_session_token(
        {
            "uid": user_record["uid"],
            "email": user_record["email"],
            "name": user_record["display_name"],
        },
        device_id=device_id,
        device_name=x_device_name,
        user_agent=ua,
        ip_address=ip,
    )
    return {
        "token": token,
        "user": {
            "uid": user_record["uid"],
            "email": user_record["email"],
            "displayName": user_record["display_name"],
            "emailVerified": bool(user_record.get("email_verified", False)),
        },
    }


@router.post("/login")
def login(
    payload: LoginRequest,
    request: Request,
    database: SqlClient = Depends(resolve_db_client),
    x_device_id: str | None = Header(default=None, alias="X-Device-Id"),
    x_device_name: str | None = Header(default=None, alias="X-Device-Name"),
):
    clean_email = payload.email.lower().strip()
    try:
        user_record = get_user_by_email(database, clean_email)
    except Exception as exc:
        raise internal("Database service unavailable. Could not verify account details.") from exc

    if not user_record or not user_record.get("password_hash") or not user_record.get("password_salt"):
        logger.warning("Login failed for %s: Account record or password credentials missing.", clean_email)
        hash_password(payload.password)  # takes as long as a check, or the time would tell that there is no account
        raise unauthorized("The email or password is incorrect.") from None

    try:
        is_valid = verify_password(payload.password, user_record["password_hash"], user_record["password_salt"])
    except Exception as exc:
        logger.warning("Error verifying password for %s: %s", clean_email, exc)
        raise unauthorized("The email or password is incorrect.") from None

    if not is_valid:
        logger.warning("Login failed for %s: Password mismatch.", clean_email)
        raise unauthorized("The email or password is incorrect.") from None

    # Transparent rehash: upgrade legacy 100k hashes to 600k on successful login
    try:
        if needs_rehash(user_record.get("password_salt", "")):
            new_hash, new_salt = hash_password(payload.password)
            update_user(
                database, user_record["uid"], {"password_hash": new_hash, "password_salt": new_salt}
            )
    except Exception as exc:
        logger.warning("Could not strengthen the password hash of %s: %s", user_record["uid"], exc)

    try:
        device_id = (x_device_id or uuid.uuid4().hex)[:64]
        ua = request.headers.get("user-agent")
        ip = request.client.host if request.client else None
        token = create_session_token(
            {
                "uid": user_record["uid"],
                "email": user_record["email"],
                "name": user_record.get("display_name"),
            },
            device_id=device_id,
            device_name=x_device_name,
            user_agent=ua,
            ip_address=ip,
        )
    except Exception as exc:
        raise internal("Failed to generate authentication token.") from exc

    return {
        "token": token,
        "user": {
            "uid": user_record["uid"],
            "email": user_record["email"],
            "displayName": user_record.get("display_name") or user_record["email"].split("@")[0],
            "emailVerified": bool(user_record.get("email_verified", False)),
        },
    }
