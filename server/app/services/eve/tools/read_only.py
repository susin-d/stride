"""Tools that only look at the workspace: they change nothing and reach no address the model chooses."""

READ_ONLY_TOOL_NAMES = frozenset(
    {
        "explain_record",
        "find_free_slots",
        "get_studio_project",
        "list_calendar_events",
        "list_eve_schedules",
        "list_studio_projects",
        "list_whatsapp_chats",
        "list_workspace_files",
        "list_workspace_records",
        "list_workspaces",
        "read_whatsapp_messages",
        "read_workspace_file",
        "recall_memories",
        "search_web",
        "search_workspace",
        "search_workspace_files",
        "workspace_insight",
    }
)

# Reading a page may tell its owner something, but doing it twice does no harm.
# Links can lead to the user's contacts and payments, so nobody else gets to read them.
REPEATABLE_TOOL_NAMES = READ_ONLY_TOOL_NAMES | {
    "browse_web", "fetch_web_page", "list_linked_records", "navigate_page", "open_record", "use_skill",
    "list_artifacts", "read_artifact",
}
