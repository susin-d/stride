"""Eve chat context — single responsibility: build the shared per-turn inputs
(RAG instructions, resolved AI config, provider client, conversation) used by
both the blocking and streaming chat orchestrators."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from dataclasses import dataclass, field
from typing import Any

from app.db import SqlClient

from app.services.ai_models import PROVIDER_CLIENTS, resolve_ai_config
from app.services.ai_models.contracts import AiConfig, ProviderClient
from app.services.eve.chat_history import model_messages
from app.services.eve.custom_instructions import custom_instructions
from app.services.eve.dispatcher import dispatch_tool
from app.services.eve.memories import build_memory_instructions
from app.services.eve.tools import EVE_TOOLS, READ_ONLY_TOOL_NAMES, REPEATABLE_TOOL_NAMES
from app.services.eve.skills import list_enabled_skills
from app.services.eve.visibility import answering_somebody_else
from app.services.mcp.connections import enabled_mcp_toolset, invoke_external_mcp
from app.services.prompts import eve_time_instructions
from app.services.prompts.artifacts import ARTIFACT_INSTRUCTIONS
from app.services.prompts.chats import TEMPORARY_CHAT_INSTRUCTIONS, page_context_instructions
from app.services.prompts.skills import chosen_skill_instructions, skill_catalog_instructions
from app.services.prompts.studio import studio_instructions
from app.services.studio.commands import can_build
from app.services.user_time import describe_now, user_zone


_REMEMBERING_TOOL = "remember_memory"
# Reused worker pool for overlapping RAG memory lookup and external MCP discovery
# with local DB reads during Eve turn setup.
_CONTEXT_POOL = ThreadPoolExecutor(max_workers=8, thread_name_prefix="eve-ctx")


def last_user_query(messages: list[dict[str, str]]) -> str | None:
    """Return the most recent user message content, used as the RAG memory query."""
    return next((message["content"] for message in reversed(messages) if message.get("role") == "user"), None)


@dataclass
class ChatContext:
    """Everything an Eve orchestrator needs to run one tool loop."""

    database: SqlClient
    user_id: str
    instructions: str
    config: AiConfig
    client: ProviderClient
    conversation: list[dict[str, str]]
    read_only: bool = False
    temporary: bool = False
    external_tools: list[dict[str, Any]] = field(default_factory=list)
    external_tool_lookup: dict[str, tuple[dict[str, Any], str]] = field(default_factory=dict)
    # Whether Eve used a tool that must not run a second time
    changed_something: bool = field(default=False, init=False)

    def _may_use(self, name: str) -> bool:
        if self.read_only:
            return name in READ_ONLY_TOOL_NAMES
        if name in self.external_tool_lookup:
            return True
        return not (self.temporary and name == _REMEMBERING_TOOL)

    @property
    def tools(self) -> list[dict[str, Any]]:
        built_ins = [tool for tool in EVE_TOOLS if self._may_use(tool["name"])]
        return built_ins if self.read_only else [*built_ins, *self.external_tools]

    def run_tool(self, name: str, arguments: dict[str, Any]) -> tuple[dict[str, Any], str | None, dict[str, Any] | None]:
        # Checked here as well: a model can name a tool it was not offered
        if not self._may_use(name):
            return {"error": f"The tool '{name}' is not available in this conversation."}, None, None
        if name in self.external_tool_lookup:
            self.changed_something = True
            server, raw_tool_name = self.external_tool_lookup[name]
            return invoke_external_mcp(server, raw_tool_name, arguments), None, None
        if name not in REPEATABLE_TOOL_NAMES:
            self.changed_something = True
        if self.read_only:
            with answering_somebody_else():
                return dispatch_tool(self.database, self.user_id, name, arguments)
        return dispatch_tool(self.database, self.user_id, name, arguments)


def resolve_chat_context(
    database: SqlClient,
    user_id: str,
    messages: list[dict[str, str]],
    provider: str | None = None,
    model: str | None = None,
    read_only: bool = False,
    skill: dict[str, Any] | None = None,
    temporary: bool = False,
    page_context: dict[str, Any] | None = None,
) -> ChatContext:
    """Build RAG memory instructions and resolve the user's AI provider client."""
    memory_future = _CONTEXT_POOL.submit(
        build_memory_instructions, database, user_id, last_user_query(messages)
    )
    mcp_future = (
        _CONTEXT_POOL.submit(enabled_mcp_toolset, database, user_id)
        if not read_only
        else None
    )

    batch = getattr(database, "batch_transaction", None)
    with (batch(user_id) if callable(batch) else nullcontext()):
        config = resolve_ai_config(database, user_id, provider_override=provider, model_override=model)
        zone = user_zone(database, user_id)
        custom_text = custom_instructions(database, user_id) if not read_only else ""
        enabled_skills = list_enabled_skills(database, user_id) if not read_only else []

    instructions = memory_future.result()
    instructions += eve_time_instructions(describe_now(zone))
    if not read_only:
        instructions += custom_text
        instructions += page_context_instructions(page_context)
        instructions += ARTIFACT_INSTRUCTIONS + studio_instructions(can_build())
        instructions += skill_catalog_instructions(enabled_skills)
    if temporary:
        instructions += TEMPORARY_CHAT_INSTRUCTIONS
    if skill:
        instructions += chosen_skill_instructions(skill["name"], skill["instructions"])
    external_tools: list[dict[str, Any]] = []
    external_lookup: dict[str, tuple[dict[str, Any], str]] = {}
    if mcp_future is not None:
        external_tools, external_lookup = mcp_future.result()
    return ChatContext(
        database=database,
        user_id=user_id,
        instructions=instructions,
        config=config,
        client=PROVIDER_CLIENTS[config.provider](config.client_options),
        conversation=model_messages(messages),
        read_only=read_only,
        temporary=temporary,
        external_tools=external_tools,
        external_tool_lookup=external_lookup,
    )
