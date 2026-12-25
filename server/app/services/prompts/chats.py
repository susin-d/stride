"""Texts that depend on the user's wishes for their chats with Eve."""

TEMPORARY_CHAT_INSTRUCTIONS = (
    "\n\nTEMPORARY CHAT: this conversation is not saved and nothing from it is remembered. "
    "If the user asks you to remember something, say that it needs a normal chat."
)


def custom_instructions_text(about_user: str, answer_style: str) -> str:
    parts = [
        f"{heading}\n{text}"
        for heading, text in (("About the user:", about_user), ("How the user wants you to answer:", answer_style))
        if text
    ]
    if not parts:
        return ""
    return "\n\nCUSTOM INSTRUCTIONS the user wrote for all chats. Follow them within your other rules.\n" + "\n".join(parts)


def page_context_instructions(page_context: dict | None) -> str:
    """Format the user's currently open Stride page/record into a concise grounding hint."""
    if not page_context or not page_context.get("page"):
        return ""
    lines = [f"- Page: {page_context['page']}"]
    if page_context.get("title"):
        lines.append(f"- Title: {page_context['title']}")
    if page_context.get("record_type") and page_context.get("record_id"):
        lines.append(f"- Open record: {page_context['record_type']} (id: {page_context['record_id']})")
    elif page_context.get("record_id"):
        lines.append(f"- Open record id: {page_context['record_id']}")
    if page_context.get("summary"):
        lines.append(f"- Context: {page_context['summary']}")
    return (
        "\n\nACTIVE SCREEN: the user currently has this Stride view open. "
        "Use it to resolve references like 'this page', 'this project', or 'here' without asking.\n"
        + "\n".join(lines)
    )
