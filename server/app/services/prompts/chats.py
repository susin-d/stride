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
