"""Eve service constants — single responsibility: workspace limits and enumerations."""

# How many records of a kind are sent to the model at once; searches and counts cover all of them
MAX_RECORDS_PER_READ = 100
WRITABLE_RESOURCES = (
    "todos", "milestones", "projects", "jobs", "hackathons", "documents", "contacts", "payments", "calendar_events",
)
SUPPORTED_RESOURCES = (*WRITABLE_RESOURCES, "notifications")
# Kept from people other than the user, whom Eve also answers on WhatsApp
PRIVATE_RESOURCES = frozenset({"contacts", "payments"})
WORKSPACE_PAGES = (
    "dashboard",
    "eve",
    "stats",
    "todo",
    "calendar",
    "mails",
    "chats",
    "calls",
    "contacts",
    "payments",
    "competitive-coding",
    "compete",
    "hackathons",
    "projects",
    "jobs",
    "documents",
    "workspace",
    "whatsapp",
    "profile",
    "themes",
    "setting",
    "usage",
)
