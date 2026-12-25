"""What the user wants Eve to know and how she should answer, in every chat."""

from app.db import SqlClient
from app.repositories.settings import load_setting, save_setting
from app.services.prompts.chats import custom_instructions_text

_SETTING = "eve-instructions"
_FIELDS = ("about_user", "answer_style")


def load_custom_instructions(database: SqlClient, user_id: str) -> dict[str, str]:
    saved = load_setting(database, user_id, _SETTING) or {}
    return {name: saved.get(name) or "" for name in _FIELDS}


def save_custom_instructions(database: SqlClient, user_id: str, about_user: str, answer_style: str) -> dict[str, str]:
    values = {"about_user": about_user.strip(), "answer_style": answer_style.strip()}
    save_setting(database, user_id, _SETTING, values)
    return values


def custom_instructions(database: SqlClient, user_id: str) -> str:
    """Text to add to Eve's instructions, empty when the user wrote none."""
    return custom_instructions_text(**load_custom_instructions(database, user_id))
