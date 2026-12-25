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
MAX_CALLS_PER_ROUND = 10
MAX_TOTAL_TOOL_CALLS = 32
MAX_IDENTICAL_CALLS = 3
MAX_CONSECUTIVE_TOOL_ERRORS = 4

_CUT_OFF_ERROR = (
    "This call was cut off because it was too long, so nothing was done. "
    "Repeat it in smaller parts: write less text or fewer files in each call."
)
_LOOP_BREAK_ERROR = (
    "Skipped repeated or excessive tool call. Stop calling this tool and answer "
    "with the information you already have."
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


def _is_error_output(serialized: str) -> bool:
    """Return True when a serialized tool result represents an error payload."""
    try:
        parsed = json.loads(serialized)
    except (TypeError, ValueError):
        return False
    return isinstance(parsed, dict) and bool(parsed.get("error"))


def _update_error_streak(
    tool_name: str,
    output: str,
    consecutive_errors: dict[str, int],
) -> bool:
    """Track consecutive errors per tool; returns True when the circuit breaker trips."""
    if _is_error_output(output):
        consecutive_errors[tool_name] = consecutive_errors.get(tool_name, 0) + 1
        return consecutive_errors[tool_name] >= MAX_CONSECUTIVE_TOOL_ERRORS
    consecutive_errors[tool_name] = 0
    return False


def _call_signature(call: Any) -> str:
    return f"{call.name}:{json.dumps(call.arguments or {}, sort_keys=True, default=str)}"


def _partition_round_calls(
    calls: list[Any],
    call_counts: dict[str, int],
    total_calls: int,
) -> tuple[list[Any], dict[str, str], int]:
    """Filter a round's calls against per-round, per-turn, and duplicate-call limits.

    Returns ``(to_run, skipped_outputs_by_call_id, new_total_calls)``.
    """
    to_run: list[Any] = []
    skipped: dict[str, str] = {}
    seen_this_round: set[str] = set()
    for call in calls:
        sig = _call_signature(call)
        prior = call_counts.get(sig, 0)
        if (
            sig in seen_this_round
            or prior >= MAX_IDENTICAL_CALLS
            or len(to_run) >= MAX_CALLS_PER_ROUND
            or total_calls >= MAX_TOTAL_TOOL_CALLS
        ):
            skipped[call.call_id] = _serialize_tool_output({"error": _LOOP_BREAK_ERROR, "tool": call.name})
            continue
        seen_this_round.add(sig)
        call_counts[sig] = prior + 1
        total_calls += 1
        to_run.append(call)
    return to_run, skipped, total_calls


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
    call_counts: dict[str, int] = {}
    consecutive_errors: dict[str, int] = {}
    total_calls = 0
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
        to_run, skipped, total_calls = _partition_round_calls(response.tool_calls, call_counts, total_calls)
        conversation.extend(client.continuation(response))
        if not to_run:
            for call in response.tool_calls:
                conversation.extend(client.tool_result_blocks(call, skipped[call.call_id]))
            logger.warning("[AI Tool Loop] Broke out of repeated tool-call loop for %s/%s", config.provider, config.model)
            break
        ran_outputs = dict(
            zip(
                (c.call_id for c in to_run),
                _run_batch(run_tool, to_run, parallel_tool_names, changed_resources, actions),
            )
        )
        tripped = False
        for call in response.tool_calls:
            output = ran_outputs.get(call.call_id) or skipped[call.call_id]
            if call.call_id in ran_outputs and _update_error_streak(call.name, output, consecutive_errors):
                tripped = True
            conversation.extend(client.tool_result_blocks(call, output))
        if tripped:
            logger.warning(
                "[AI Tool Loop] Broke out after %d consecutive tool errors for %s/%s",
                MAX_CONSECUTIVE_TOOL_ERRORS, config.provider, config.model,
            )
            break
        if total_calls >= MAX_TOTAL_TOOL_CALLS:
            logger.warning("[AI Tool Loop] Reached max total tool calls (%d) for %s/%s", MAX_TOTAL_TOOL_CALLS, config.provider, config.model)
            break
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
    call_counts: dict[str, int] = {}
    consecutive_errors: dict[str, int] = {}
    total_calls = 0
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
        to_run, skipped, total_calls = _partition_round_calls(response.tool_calls, call_counts, total_calls)
        conversation.extend(client.continuation(response))
        if not to_run:
            for call in response.tool_calls:
                conversation.extend(client.tool_result_blocks(call, skipped[call.call_id]))
            logger.warning("[AI Tool Loop] Broke out of repeated tool-call loop for %s/%s", config.provider, config.model)
            break
        tripped = False
        if _can_run_parallel(to_run, parallel_tool_names):
            for call in to_run:
                yield {"type": "tool_start", "name": call.name, "arguments": call.arguments, "call_id": call.call_id}
            ran_outputs = dict(
                zip(
                    (c.call_id for c in to_run),
                    _run_batch(run_tool, to_run, parallel_tool_names, changed_resources, actions),
                )
            )
            for call in response.tool_calls:
                output = ran_outputs.get(call.call_id)
                if output is not None:
                    yield {"type": "tool_end", "name": call.name, "output": output, "call_id": call.call_id}
                    conversation.extend(client.tool_result_blocks(call, output))
                    if _update_error_streak(call.name, output, consecutive_errors):
                        tripped = True
                else:
                    conversation.extend(client.tool_result_blocks(call, skipped[call.call_id]))
        else:
            for call in response.tool_calls:
                if call.call_id in skipped:
                    conversation.extend(client.tool_result_blocks(call, skipped[call.call_id]))
                    continue
                yield {"type": "tool_start", "name": call.name, "arguments": call.arguments, "call_id": call.call_id}
                output, changed_resource, action = _execute_one(run_tool, call)
                _record_side_effects(changed_resource, action, changed_resources, actions)
                yield {"type": "tool_end", "name": call.name, "output": output, "call_id": call.call_id}
                conversation.extend(client.tool_result_blocks(call, output))
                if _update_error_streak(call.name, output, consecutive_errors):
                    tripped = True
        if tripped:
            logger.warning(
                "[AI Tool Loop] Broke out after %d consecutive tool errors for %s/%s",
                MAX_CONSECUTIVE_TOOL_ERRORS, config.provider, config.model,
            )
            break
        if total_calls >= MAX_TOTAL_TOOL_CALLS:
            logger.warning("[AI Tool Loop] Reached max total tool calls (%d) for %s/%s", MAX_TOTAL_TOOL_CALLS, config.provider, config.model)
            break
    yield from _synthesize_stream(
        client, config, instructions, conversation, changed_resources, actions, usage_user_id, usage_kind
    )
