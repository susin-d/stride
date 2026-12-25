"""Eve tool catalog — composes per-domain tool lists into EVE_TOOLS."""

from app.services.eve.tools.artifacts import ARTIFACT_TOOLS
from app.services.eve.tools.browser import BROWSER_TOOLS
from app.services.eve.tools.calendar import CALENDAR_TOOLS
from app.services.eve.tools.files import FILES_TOOLS
from app.services.eve.tools.http import HTTP_TOOLS
from app.services.eve.tools.links import LINK_TOOLS
from app.services.eve.tools.media import MEDIA_TOOLS
from app.services.eve.tools.memory import MEMORY_TOOLS
from app.services.eve.tools.navigation import NAVIGATION_TOOLS
from app.services.eve.tools.read_only import READ_ONLY_TOOL_NAMES, REPEATABLE_TOOL_NAMES
from app.services.eve.tools.schedule import SCHEDULE_TOOLS
from app.services.eve.tools.search import SEARCH_TOOLS
from app.services.eve.tools.skills import SKILL_TOOLS
from app.services.eve.tools.studio import STUDIO_TOOLS
from app.services.eve.tools.tables import TABLE_TOOLS
from app.services.eve.tools.ui import UI_TOOLS
from app.services.eve.tools.utility import UTILITY_TOOLS
from app.services.eve.tools.web import WEB_TOOLS
from app.services.eve.tools.whatsapp import WHATSAPP_TOOLS
from app.services.eve.tools.workspace import WORKSPACE_TOOLS

__all__ = ["EVE_TOOLS", "READ_ONLY_TOOL_NAMES", "REPEATABLE_TOOL_NAMES"]

EVE_TOOLS = (
    WORKSPACE_TOOLS
    + LINK_TOOLS
    + NAVIGATION_TOOLS
    + SEARCH_TOOLS
    + MEMORY_TOOLS
    + SCHEDULE_TOOLS
    + FILES_TOOLS
    + WHATSAPP_TOOLS
    + WEB_TOOLS
    + STUDIO_TOOLS
    + SKILL_TOOLS
    + ARTIFACT_TOOLS
    + MEDIA_TOOLS
    + BROWSER_TOOLS
    + UTILITY_TOOLS
    + TABLE_TOOLS
    + CALENDAR_TOOLS
    + HTTP_TOOLS
    + UI_TOOLS
)
