"""AI tool loop — single responsibility: drive provider tool-calling rounds until
the model produces a final answer, for both blocking and streaming calls."""

from concurrent.futures import ThreadPoolExecutor
import json
import logging
from collections.abc import Callable, Collection, Iterator
from typing import Any

from pydantic import ValidationError

from app.services.ai_models.catalog import MAX_TOOL_ROUNDS
from app.services.ai_models.contracts import AIServiceError, AiConfig, ProviderClient, ProviderResponse
from app.services.usage import log_usage

logger = logging.getLogger(__name__)

MAX_TOOL_OUTPUT_CHARS = 24_000
_MAX_PARALLEL_TOOLS = 4

_CUT_OFF_ERROR = (
    "This call was cut off because it was too long, so nothing was done. "
    "Repeat it in smaller parts: write less text or fewer files in each call."
)
_NO_RESPONSE_FALLBACK = "I could not generate a response. Please try again."
_SYNTHESIS_NUDGE = (
    "You have reached the tool-call limit for this turn. "
    "Do not call any more tools. Synthesize a clear, complete answer from the "
    "information you already gathered, and briefly note anything left unchecked."
)


def _serialize_tool_output(result: Any, max_chars: int = MAX_TOOL_OUTPUT_CHARS) -> str:
    """Serialize a tool result to JSON, bounding oversized payloads so they do not
    blow the model context window."""
    raw = json.dumps(result, default=str)
    if len(raw) <= max_chars:
        return raw
    preview_limit = max(1_000, max_chars - 300)
    return json.dumps(
        {
            "_truncated": True,
            "original_chars": len(raw),
            "preview": raw[:preview_limit],
            "hint": "Output was truncated for length. Narrow your query or filter to inspect specific fields.",
        }
    )


def _execute_one(
    run_tool: Callable[[str, dict[str, Any]], tuple[Any, str | None, dict[str, Any] | None]],
    call,
) -> tuple[str, str | None, dict[str, Any] | None]:
    """Execute one tool call without mutating shared lists (safe for worker threads)."""
    if call.cut_off:
        logger.warning("[AI Tool Loop] Tool '%s' was cut off by the output limit", call.name)
        return _serialize_tool_output({"error": _CUT_OFF_ERROR, "tool": call.name}), None, None
    try:
        result, changed_resource, action = run_tool(call.name, call.arguments)
        return _serialize_tool_output(result), changed_resource, action
    except (KeyError, TypeError, ValueError, ValidationError) as error:
        logger.warning("[AI Tool Loop] Tool '%s' returned error: %s", call.name, error)
        return (
            _serialize_tool_output(
                {
                    "error": str(error),
                    "tool": call.name,
                    "hint": "Check argument names and types, then retry or adjust your approach.",
                }
            ),
            None,
            None,
        )
    except Exception as error:
        logger.error(
            "[AI Tool Loop] Unexpected failure in tool '%s': %s: %s",
            call.name,
            type(error).__name__,
            error,
            exc_info=True,
        )
        return (
            _serialize_tool_output(
                {
                    "error": f"Tool execution failed: {type(error).__name__}: {error}",
                    "tool": call.name,
                    "hint": "Retry once if transient, or answer using available information.",
                }
            ),
            None,
            None,
        )


def _record_side_effects(
    changed_resource: str | None,
    action: dict[str, Any] | None,
    changed_resources: list[str],
    actions: list[dict[str, Any]],
) -> None:
    if changed_resource and changed_resource not in changed_resources:
        changed_resources.append(changed_resource)
    if action:
        actions.append(action)


def _can_run_parallel(calls: list[Any], parallel_tool_names: Collection[str]) -> bool:
    return (
        len(calls) > 1
        and bool(parallel_tool_names)
        and all(call.name in parallel_tool_names for call in calls)
    )


def _run_batch(
    run_tool: Callable[[str, dict[str, Any]], tuple[Any, str | None, dict[str, Any] | None]],
    calls: list[Any],
    parallel_tool_names: Collection[str],
    changed_resources: list[str],
    actions: list[dict[str, Any]],
) -> list[str]:
    """Run a round's tool calls — in parallel when all are repeatable/read-only,
    otherwise sequentially — returning serialized outputs in exact call order."""
    if _can_run_parallel(calls, parallel_tool_names):
        workers = min(_MAX_PARALLEL_TOOLS, len(calls))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = [pool.submit(_execute_one, run_tool, call) for call in calls]
            results = [future.result() for future in futures]
    else:
        results = [_execute_one(run_tool, call) for call in calls]

    outputs: list[str] = []
    for output, changed_resource, action in results:
        _record_side_effects(changed_resource, action, changed_resources, actions)
        outputs.append(output)
    return outputs


def _synthesize_blocking(
    client: ProviderClient,
    config: AiConfig,
    instructions: str,
    conversation: list[dict[str, Any]],
    usage_user_id: str | None,
    usage_kind: str,
) -> str:
    logger.warning(
        "[AI Tool Loop] Reached max tool rounds (%d) for %s/%s — running final synthesis",
        MAX_TOOL_ROUNDS,
        config.provider,
        config.model,
    )
    synthesis_instructions = f"{instructions}\n\n{_SYNTHESIS_NUDGE}"
    response = client.call(config.model, synthesis_instructions, conversation, [])
    if usage_user_id:
        log_usage(usage_user_id, config.provider, config.model, usage_kind, response.raw, response.text)
    return response.text or _NO_RESPONSE_FALLBACK


def _synthesize_stream(
    client: ProviderClient,
    config: AiConfig,
    instructions: str,
    conversation: list[dict[str, Any]],
    changed_resources: list[str],
    actions: list[dict[str, Any]],
    usage_user_id: str | None,
    usage_kind: str,
) -> Iterator[dict[str, Any]]:
    logger.warning(
        "[AI Tool Loop] Reached max tool rounds (%d) for %s/%s — streaming final synthesis",
        MAX_TOOL_ROUNDS,
        config.provider,
        config.model,
    )
    synthesis_instructions = f"{instructions}\n\n{_SYNTHESIS_NUDGE}"
    final_response: ProviderResponse | None = None
    for chunk in client.call_stream(config.model, synthesis_instructions, conversation, []):
        if chunk.kind == "text_delta":
            yield {"type": "delta", "text": chunk.text}
        elif chunk.kind == "thinking_delta":
            yield {"type": "thinking", "text": chunk.text}
        elif chunk.kind == "final" and chunk.response is not None:
            final_response = chunk.response
    if final_response is not None and usage_user_id:
        log_usage(
            usage_user_id,
            config.provider,
            config.model,
            usage_kind,
            final_response.raw,
            final_response.text,
        )
    text = (final_response.text if final_response else None) or _NO_RESPONSE_FALLBACK
    yield {
        "type": "done",
        "message": text,
        "changed_resources": changed_resources,
        "actions": actions,
    }


def run_tool_loop(
    client: ProviderClient,
    config: AiConfig,
    instructions: str,
    conversation: list[dict[str, str]],
    tools: list[dict[str, Any]],
    run_tool: Callable[[str, dict[str, Any]], tuple[Any, str | None, dict[str, Any] | None]],
    usage_user_id: str | None = None,
    usage_kind: str = "chat",
    parallel_tool_names: Collection[str] = (),
) -> tuple[str, list[str], list[dict[str, Any]]]:
    """Run the provider tool-calling loop until the model stops calling tools."""
    conversation = client.normalize_messages(conversation)
    changed_resources: list[str] = []
    actions: list[dict[str, Any]] = []
    for _round_idx in range(MAX_TOOL_ROUNDS):
        response = client.call(config.model, instructions, conversation, tools)
        if usage_user_id:
            log_usage(usage_user_id, config.provider, config.model, usage_kind, response.raw, response.text)
        if not response.tool_calls:
            return (
                response.text or _NO_RESPONSE_FALLBACK,
                changed_resources,
                actions,
            )
        conversation.extend(client.continuation(response))
        outputs = _run_batch(run_tool, response.tool_calls, parallel_tool_names, changed_resources, actions)
        for call, output in zip(response.tool_calls, outputs):
            conversation.extend(client.tool_result_blocks(call, output))
    text = _synthesize_blocking(client, config, instructions, conversation, usage_user_id, usage_kind)
    return text, changed_resources, actions


def run_tool_loop_stream(
    client: ProviderClient,
    config: AiConfig,
    instructions: str,
    conversation: list[dict[str, str]],
    tools: list[dict[str, Any]],
    run_tool: Callable[[str, dict[str, Any]], tuple[Any, str | None, dict[str, Any] | None]],
    usage_user_id: str | None = None,
    usage_kind: str = "chat",
    parallel_tool_names: Collection[str] = (),
) -> Iterator[dict[str, Any]]:
    """Run the provider tool-calling loop with streamed text deltas."""
    conversation = client.normalize_messages(conversation)
    changed_resources: list[str] = []
    actions: list[dict[str, Any]] = []
    for _round_idx in range(MAX_TOOL_ROUNDS):
        final_response: ProviderResponse | None = None
        for chunk in client.call_stream(config.model, instructions, conversation, tools):
            if chunk.kind == "text_delta":
                yield {"type": "delta", "text": chunk.text}
            elif chunk.kind == "thinking_delta":
                yield {"type": "thinking", "text": chunk.text}
            elif chunk.kind == "final" and chunk.response is not None:
                final_response = chunk.response
        if final_response is None:
            raise AIServiceError("Provider stream ended without a final response.")
        response = final_response
        if usage_user_id:
            log_usage(usage_user_id, config.provider, config.model, usage_kind, response.raw, response.text)
        if not response.tool_calls:
            yield {
                "type": "done",
                "message": response.text or _NO_RESPONSE_FALLBACK,
                "changed_resources": changed_resources,
                "actions": actions,
            }
            return
        conversation.extend(client.continuation(response))
        if _can_run_parallel(response.tool_calls, parallel_tool_names):
            for call in response.tool_calls:
                yield {"type": "tool_start", "name": call.name, "arguments": call.arguments, "call_id": call.call_id}
            outputs = _run_batch(run_tool, response.tool_calls, parallel_tool_names, changed_resources, actions)
            for call, output in zip(response.tool_calls, outputs):
                yield {"type": "tool_end", "name": call.name, "output": output, "call_id": call.call_id}
                conversation.extend(client.tool_result_blocks(call, output))
        else:
            for call in response.tool_calls:
                yield {"type": "tool_start", "name": call.name, "arguments": call.arguments, "call_id": call.call_id}
                output, changed_resource, action = _execute_one(run_tool, call)
                _record_side_effects(changed_resource, action, changed_resources, actions)
                yield {"type": "tool_end", "name": call.name, "output": output, "call_id": call.call_id}
                conversation.extend(client.tool_result_blocks(call, output))
    yield from _synthesize_stream(
        client, config, instructions, conversation, changed_resources, actions, usage_user_id, usage_kind
    )
