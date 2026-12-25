"""Eve skill tool definitions — single responsibility: loading a skill's instructions."""
from app.services.prompts.skills import SKILL_DESCRIPTIONS as D

SKILL_TOOLS = [
    {
        "type": "function",
        "name": "use_skill",
        "description": D["use_skill"],
        "parameters": {
            "type": "object",
            "properties": {"command": {"type": "string", "minLength": 1, "description": D["use_skill.command"]}},
            "required": ["command"],
            "additionalProperties": False,
        },
        "strict": True,
    },
]
