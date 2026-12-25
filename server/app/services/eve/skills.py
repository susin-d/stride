"""Eve's skills — single responsibility: the skills that come with Eve together with the user's own."""

from typing import Any

from app.db import SqlClient
from app.repositories.eve_skills import EveSkillRepository
from app.repositories.settings import load_setting, save_setting
from app.services.prompts.skills import BUILT_IN_SKILLS

MAX_OWN_SKILLS = 50
_SETTING = "eve-skills"
_BUILT_IN_PREFIX = "builtin-"

Skill = dict[str, Any]


class SkillError(ValueError):
    """The skill cannot be used or saved; the message is for the user."""


class SkillNotFoundError(SkillError):
    pass


def _disabled_commands(database: SqlClient, user_id: str) -> set[str]:
    return set((load_setting(database, user_id, _SETTING) or {}).get("disabled") or [])


def _built_in_skills(disabled: set[str]) -> list[Skill]:
    return [
        {
            "id": f"{_BUILT_IN_PREFIX}{skill.command}",
            **skill._asdict(),
            "enabled": skill.command not in disabled,
            "built_in": True,
        }
        for skill in BUILT_IN_SKILLS
    ]


def list_skills(database: SqlClient, user_id: str) -> list[Skill]:
    own = EveSkillRepository(database, user_id).list(order_by="created_at", limit=MAX_OWN_SKILLS)
    return [{**skill, "built_in": False} for skill in own] + _built_in_skills(_disabled_commands(database, user_id))


def list_enabled_skills(database: SqlClient, user_id: str) -> list[Skill]:
    return [skill for skill in list_skills(database, user_id) if skill["enabled"]]


def get_skill(database: SqlClient, user_id: str, skill_id: str) -> Skill:
    skill = next((skill for skill in list_skills(database, user_id) if skill["id"] == skill_id), None)
    if skill is None:
        raise SkillNotFoundError("This skill does not exist anymore.")
    return skill


def find_enabled_skill(database: SqlClient, user_id: str, command: str) -> Skill:
    skill = next((s for s in list_enabled_skills(database, user_id) if s["command"] == command), None)
    if skill is None:
        raise SkillNotFoundError(f"There is no skill '{command}'.")
    return skill


def _require_free_command(database: SqlClient, user_id: str, command: str, skill_id: str | None = None) -> None:
    if any(s["command"] == command and s["id"] != skill_id for s in list_skills(database, user_id)):
        raise SkillError(f"You already have a skill with the command /{command}.")


def create_skill(database: SqlClient, user_id: str, values: dict[str, Any]) -> Skill:
    repository = EveSkillRepository(database, user_id)
    if repository.count() >= MAX_OWN_SKILLS:
        raise SkillError(f"You can have up to {MAX_OWN_SKILLS} skills of your own.")
    _require_free_command(database, user_id, values["command"])
    return {**repository.create(values), "built_in": False}


def _update_built_in(database: SqlClient, user_id: str, skill: Skill, changes: dict[str, Any]) -> Skill:
    if set(changes) != {"enabled"}:
        raise SkillError("Skills that come with Eve cannot be changed. Make a copy instead.")
    disabled = _disabled_commands(database, user_id) - {skill["command"]}
    if not changes["enabled"]:
        disabled.add(skill["command"])
    save_setting(database, user_id, _SETTING, {"disabled": sorted(disabled)})
    return {**skill, "enabled": bool(changes["enabled"])}


def update_skill(database: SqlClient, user_id: str, skill_id: str, changes: dict[str, Any]) -> Skill:
    skill = get_skill(database, user_id, skill_id)
    if skill["built_in"]:
        return _update_built_in(database, user_id, skill, changes)
    if changes.get("command"):
        _require_free_command(database, user_id, changes["command"], skill_id)
    updated = EveSkillRepository(database, user_id).update(skill_id, changes)
    if updated is None:
        raise SkillNotFoundError("This skill does not exist anymore.")
    return {**updated, "built_in": False}


def delete_skill(database: SqlClient, user_id: str, skill_id: str) -> None:
    if get_skill(database, user_id, skill_id)["built_in"]:
        raise SkillError("Skills that come with Eve can be turned off but not deleted.")
    EveSkillRepository(database, user_id).delete(skill_id)
