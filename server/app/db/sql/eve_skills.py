"""Skills the user wrote for Eve."""

from typing import Any

from app.db.sql.table import Table
from app.db.sql.values import iso
from app.models import EveSkill


def skill_to_dict(skill: EveSkill) -> dict[str, Any]:
    return {
        "id": skill.id,
        "name": skill.name,
        "command": skill.command,
        "description": skill.description,
        "instructions": skill.instructions,
        "enabled": skill.enabled,
        "created_at": iso(skill.created_at),
        "updated_at": iso(skill.updated_at),
    }


EVE_SKILLS = Table(
    EveSkill,
    skill_to_dict,
    writable=frozenset({"name", "command", "description", "instructions", "enabled"}),
)
