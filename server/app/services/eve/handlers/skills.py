"""Skill handler — single responsibility: hand Eve the instructions of a skill."""

from app.db import SqlClient
from app.services.eve.skills import find_enabled_skill


def handle_use_skill(database: SqlClient, user_id: str, arguments: dict) -> tuple[dict, None, None]:
    skill = find_enabled_skill(database, user_id, arguments["command"].strip().lstrip("/"))
    return {"name": skill["name"], "instructions": skill["instructions"]}, None, None
