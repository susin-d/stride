"""Shared helpers used across the authentication feature-group routes."""

import logging

from fastapi import Header, HTTPException
from itsdangerous import URLSafeTimedSerializer

from app.core.auth import bearer_token, create_serializer, get_current_user_from_token_async
from app.services.email import EmailDeliveryError, send_welcome_email

logger = logging.getLogger(__name__)


def _send_welcome_email_best_effort(to_email: str, user_name: str) -> None:
    try:
        send_welcome_email(to_email=to_email, user_name=user_name)
    except EmailDeliveryError as exc:
        logger.warning("Welcome email to %s could not be delivered: %s", to_email, exc)


def state_serializer() -> URLSafeTimedSerializer:
    return create_serializer("stride-google-auth-state")


def combine_token_serializer() -> URLSafeTimedSerializer:
    return create_serializer("stride-combine-account-token")


async def get_current_user_optional(
    authorization: str | None = Header(default=None),
) -> dict | None:
    token = bearer_token(authorization)
    if not token:
        return None
    try:
        return await get_current_user_from_token_async(token)
    except HTTPException:
        return None
