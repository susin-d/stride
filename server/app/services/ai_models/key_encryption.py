"""Encrypts users' own AI provider keys for storage in the ``ai-models`` setting.

Keys saved before encryption existed have no prefix. They are still readable, and
the next save of the setting encrypts them.
"""

import logging

from cryptography.fernet import InvalidToken

from app.services.ai_models.contracts import AIServiceError
from app.services.oauth import decrypt_google_token, encrypt_google_token, require_google_oauth_config

logger = logging.getLogger(__name__)

ENCRYPTED_KEY_PREFIX = "enc:v1:"


class AiKeyEncryptionError(AIServiceError):
    """The server has no secret to encrypt or decrypt users' AI keys with."""

    def __init__(self) -> None:
        super().__init__(
            "Your own AI provider keys cannot be used because encryption is not configured on the server. "
            "Set GOOGLE_OAUTH_CLIENT_ID, GOOGLE_OAUTH_CLIENT_SECRET and GOOGLE_OAUTH_STATE_SECRET.",
            kind="key_encryption",
            status_code=503,
        )


def _require_encryption_secret() -> None:
    try:
        require_google_oauth_config()
    except RuntimeError as error:
        raise AiKeyEncryptionError() from error


def is_encrypted_key(value: str) -> bool:
    return value.startswith(ENCRYPTED_KEY_PREFIX)


def encrypt_user_key(key: str) -> str:
    _require_encryption_secret()
    return ENCRYPTED_KEY_PREFIX + encrypt_google_token(key)


def decrypt_user_key(provider: str, value: str) -> str | None:
    """Return the plain key, or None when it was encrypted with a different secret."""
    if not is_encrypted_key(value):
        return value
    _require_encryption_secret()
    try:
        return decrypt_google_token(value.removeprefix(ENCRYPTED_KEY_PREFIX))
    except InvalidToken:
        logger.warning("A saved %s key was encrypted with a different secret; the user must enter it again", provider)
        return None
