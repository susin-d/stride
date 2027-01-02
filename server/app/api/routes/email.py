import logging
from html import escape

from fastapi import APIRouter, Depends
from app.db import SqlClient
from app.core.dependencies import resolve_db_client
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from pydantic import BaseModel, EmailStr

from app.core.auth import create_serializer, get_current_user
from app.core.cache import cache_invalidate_prefix
from app.core.config import settings
from app.core.errors import bad_gateway, bad_request, forbidden, not_found
from app.core.threads import run_slow
from app.repositories.users import mark_email_verified
from app.services.email import (
    EmailDeliveryError,
    send_announcement_email,
    send_email,
    send_reminder_email,
    send_verification_email,
    send_welcome_email,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/email")


def _ensure_email_sent(sent: bool, target_email: str, email_kind: str) -> None:
    if not sent:
        raise bad_gateway(f"Failed to send {email_kind} to {target_email}. Please check SMTP configuration and try again.")


def _deliver_email(send_func, target_email: str, email_kind: str, **kwargs) -> bool:
    try:
        return send_func(**kwargs)
    except EmailDeliveryError as exc:
        logger.warning("Could not send %s: %s", email_kind, exc)
        raise bad_gateway(f"Failed to send {email_kind} to {target_email}. Please try again later.") from exc


def _own_address(user: dict, requested: str | None) -> str:
    """Mail with a text of the user's choice only goes to that user: in the name of Stride it could mislead others."""
    own = user.get("email") or ""
    if not own:
        raise bad_request("User does not have a valid email address.")
    if requested and requested.lower() != own.lower():
        raise forbidden("You can only send this email to your own address.")
    return own


def email_token_serializer() -> URLSafeTimedSerializer:
    return create_serializer("stride-email-verification")


class VerifyEmailRequest(BaseModel):
    token: str


class AnnouncementRequest(BaseModel):
    title: str
    message: str
    to_email: EmailStr | None = None


class ReminderEmailRequest(BaseModel):
    reminder_title: str
    reminder_type: str = "Task Reminder"
    due_time: str | None = "Today"
    description: str | None = None
    to_email: EmailStr | None = None


class TestEmailRequest(BaseModel):
    to_email: EmailStr | None = None


@router.get("/status")
async def get_email_status(user: dict = Depends(get_current_user)):
    return {
        "smtp_configured": bool(settings.smtp_host),
        "from_email": settings.smtp_from_email,
        "host": settings.smtp_host or "Not Configured",
        "port": settings.smtp_port,
        "tls_enabled": settings.smtp_use_tls,
    }


@router.post("/send-test")
async def send_test_email(
    payload: TestEmailRequest | None = None,
    user: dict = Depends(get_current_user),
):
    target_email = _own_address(user, payload.to_email if payload else None)

    user_name = user.get("name") or target_email.split("@")[0]
    subject = "Stride Mail Service Test"
    body_html = f"""
    <div style="background-color:#09090b; color:#fafafa; font-family:sans-serif; padding:32px; border-radius:8px;">
      <h2 style="color:#ffffff;">Stride Email System Test</h2>
      <p style="color:#a1a1aa;">Hello {escape(user_name)},</p>
      <p style="color:#a1a1aa;">This is a test email sent from your Stride platform to verify SMTP configuration and background delivery.</p>
      <div style="background-color:#18181b; border:1px solid #27272a; padding:12px; border-radius:4px; font-size:12px; color:#e4e4e7;">
        Status: Operating Normally • Time: Server UTC
      </div>
    </div>
    """
    body_text = f"Stride Mail Test for {user_name}. SMTP service operating normally."

    sent = await run_slow(
        _deliver_email,
        send_email,
        target_email,
        "test email",
        to_email=target_email,
        subject=subject,
        body_html=body_html,
        body_text=body_text,
    )
    _ensure_email_sent(sent, target_email, "test email")
    return {"message": f"Test email sent to {target_email}.", "sent": True}


@router.post("/resend-welcome")
async def resend_welcome(
    user: dict = Depends(get_current_user),
):
    target_email = user.get("email")
    if not target_email:
        raise bad_request("User does not have a valid email address.")
    display_name = user.get("name") or target_email.split("@")[0]

    sent = await run_slow(
        _deliver_email,
        send_welcome_email,
        target_email,
        "welcome email",
        to_email=target_email,
        user_name=display_name,
    )
    _ensure_email_sent(sent, target_email, "welcome email")
    return {"message": f"Welcome email sent to {target_email}.", "sent": True}


@router.post("/send-verification")
async def request_email_verification(
    user: dict = Depends(get_current_user),
):
    target_email = user.get("email")
    if not target_email:
        raise bad_request("User does not have a valid email address.")
    display_name = user.get("name") or target_email.split("@")[0]

    token = email_token_serializer().dumps({
        "uid": user["uid"],
        "email": target_email,
        "action": "verify_email",
    })

    sent = await run_slow(
        _deliver_email,
        send_verification_email,
        target_email,
        "verification email",
        to_email=target_email,
        user_name=display_name,
        verification_token=token,
    )
    _ensure_email_sent(sent, target_email, "verification email")
    return {"message": f"Verification link email sent to {target_email}.", "sent": True}


@router.post("/verify-email/confirm")
def confirm_email_verification(
    payload: VerifyEmailRequest,
    database: SqlClient = Depends(resolve_db_client),
    user: dict = Depends(get_current_user),
):
    try:
        data = email_token_serializer().loads(payload.token, max_age=86400)
    except SignatureExpired:
        raise bad_request("Verification token has expired. Please request a new verification email.") from None
    except BadSignature:
        raise bad_request("Invalid verification token.") from None

    if data.get("action") != "verify_email" or not data.get("uid"):
        raise bad_request("Invalid token payload.")

    uid = data["uid"]
    # Otherwise the owner of an address could confirm an account that a stranger made with it
    if uid != user["uid"]:
        raise forbidden("Sign in to the account you want to verify, then open the link again.")
    success = mark_email_verified(database, uid)
    if not success:
        raise not_found("User record not found.")

    cache_invalidate_prefix(f"auth:me:{uid}")
    return {"message": "Email address verified successfully."}


@router.post("/send-announcement")
async def send_announcement(
    payload: AnnouncementRequest,
    user: dict = Depends(get_current_user),
):
    target_email = _own_address(user, payload.to_email)

    display_name = user.get("name") or target_email.split("@")[0]

    sent = await run_slow(
        _deliver_email,
        send_announcement_email,
        target_email,
        "announcement email",
        to_email=target_email,
        user_name=display_name,
        title=payload.title,
        message=payload.message,
    )
    _ensure_email_sent(sent, target_email, "announcement email")
    return {"message": f"Announcement email sent to {target_email}.", "sent": True}


@router.post("/send-reminder")
async def send_reminder(
    payload: ReminderEmailRequest,
    user: dict = Depends(get_current_user),
):
    target_email = _own_address(user, payload.to_email)

    display_name = user.get("name") or target_email.split("@")[0]

    sent = await run_slow(
        _deliver_email,
        send_reminder_email,
        target_email,
        "reminder email",
        to_email=target_email,
        user_name=display_name,
        reminder_title=payload.reminder_title,
        reminder_type=payload.reminder_type,
        due_time=payload.due_time or "Today",
        description=payload.description or "",
    )
    _ensure_email_sent(sent, target_email, "reminder email")
    return {"message": f"Reminder email sent to {target_email}.", "sent": True}

