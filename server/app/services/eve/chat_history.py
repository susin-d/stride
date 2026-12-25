"""Eve chat history — single responsibility: what a conversation looks like when it is
sent to a model and when it is saved."""

import json
from typing import Any

# About 30,000 tokens. Older messages stay saved but are not sent to the model.
MAX_MODEL_CHARS = 120_000
MAX_SAVED_ARGUMENT_CHARS = 200
MAX_SAVED_ERROR_CHARS = 300

_CONTEXT_LINE_PREFIX = "[Context]"
# What a tool returned that the chat can show again later; everything else is only for the model
_SHOWN_RESULT_KEYS = ("path", "artifact", "project", "plan")
_MAX_SAVED_SOURCES = 10
_WEB_TOOLS = frozenset({"browse_web", "fetch_web_page", "read_web_page", "search_web", "web_search"})

Message = dict[str, Any]


def _describe_attachment(attachment: dict[str, Any]) -> str:
    text = attachment.get("text")
    if text:
        return f"[Attached file: {attachment['name']}]\n```\n{text}\n```"
    return f"[Attached file: {attachment['name']} ({attachment.get('mime_type') or 'file'})]"


def _model_message(message: Message) -> Message:
    attachments = message.get("attachments") or []
    if message["role"] != "user" or not attachments:
        return {"role": message["role"], "content": message["content"]}
    files = "\n\n".join(_describe_attachment(attachment) for attachment in attachments)
    # Provider clients read the images from ``attachments``
    images = [attachment for attachment in attachments if attachment.get("data_url")]
    return {"role": "user", "content": f"{files}\n\n{message['content']}", **({"attachments": images} if images else {})}


def model_messages(messages: list[Message], max_chars: int = MAX_MODEL_CHARS) -> list[Message]:
    """The newest messages that fit, with file contents added. The last one is always included."""
    chosen: list[Message] = []
    size = 0
    for message in reversed(messages):
        prepared = _model_message(message)
        size += len(prepared["content"])
        if chosen and size > max_chars:
            break
        chosen.append(prepared)
    chosen.reverse()
    # Providers expect a conversation to start with the user
    while len(chosen) > 1 and len(chosen) < len(messages) and chosen[0]["role"] != "user":
        chosen.pop(0)
    return chosen


def visible_history(messages: list[Message]) -> list[Message]:
    """Messages as the user saw them, without the page context added for the model or image data."""
    history = []
    for entry in messages:
        lines = entry["content"].split("\n")
        while lines and lines[0].startswith(_CONTEXT_LINE_PREFIX):
            lines.pop(0)
        message: Message = {"role": entry["role"], "content": "\n".join(lines).strip() or entry["content"]}
        if entry.get("attachments"):
            message["attachments"] = [
                {key: value for key, value in attachment.items() if key != "data_url"}
                for attachment in entry["attachments"]
            ]
        history.append(message)
    return history


def keep_saved_details(history: list[Message], saved: list[Message]) -> list[Message]:
    """Clients send back only role and text, so take the rest, such as tool steps, from what is saved."""
    merged = list(history)
    for index, (message, stored) in enumerate(zip(history, saved)):
        if (message["role"], message["content"]) == (stored.get("role"), stored.get("content")):
            merged[index] = {**stored, **message}
    return merged


def _short_arguments(arguments: Any) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        return {}
    return {
        name: value[:MAX_SAVED_ARGUMENT_CHARS] if isinstance(value, str) else value
        for name, value in arguments.items()
        if isinstance(value, (str, int, float, bool))
    }


def _web_sources(output: dict[str, Any]) -> list[dict[str, str]]:
    """The pages a web tool found or read."""
    results = output.get("results")
    pages = results if isinstance(results, list) else [output]
    return [
        {"title": str(page.get("title") or page["url"])[:MAX_SAVED_ARGUMENT_CHARS], "url": page["url"]}
        for page in pages
        if isinstance(page, dict) and str(page.get("url") or "").startswith(("http://", "https://"))
    ][:_MAX_SAVED_SOURCES]


def record_step(steps: list[dict[str, Any]], event: dict[str, Any]) -> None:
    """Add a tool event of the stream to the steps that are saved with the reply."""
    if event["type"] == "tool_start":
        steps.append(
            {"id": event["call_id"], "name": event["name"], "arguments": _short_arguments(event.get("arguments"))}
        )
    elif event["type"] == "tool_end":
        step = next((s for s in reversed(steps) if s["id"] == event["call_id"] and "result" not in s), None)
        if step is None:
            return
        try:
            output = json.loads(event.get("output") or "{}")
        except json.JSONDecodeError:
            output = {}
        output = output if isinstance(output, dict) else {}
        step["result"] = {key: output[key] for key in _SHOWN_RESULT_KEYS if key in output}
        if step["name"] in _WEB_TOOLS and (sources := _web_sources(output)):
            step["result"]["sources"] = sources
        if output.get("error"):
            step["result"]["error"] = str(output["error"])[:MAX_SAVED_ERROR_CHARS]


def reply_message(text: str, steps: list[dict[str, Any]]) -> Message:
    return {"role": "assistant", "content": text, **({"steps": steps} if steps else {})}
