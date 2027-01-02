"""SQLAlchemy Declarative Models for Stride.

One module per domain (`user`, `workspace`, `calls`, `eve`, `settings`,
`workspace_files`, `whatsapp`, `sessions`, `usage` plus shared helpers in
`_shared`); this package entry point is a thin facade re-exporting the public
API so existing `from app.models import X` call sites keep working.
"""

from app.models._shared import generate_uuid, utc_now
from app.models.booking import BookingLink
from app.models.calls import Call
from app.models.eve import EveMemory, EveSchedule, EveSession
from app.models.eve_artifact import EveArtifact
from app.models.eve_skill import EveSkill
from app.models.focus import FocusSession
from app.models.integration_account import IntegrationAccount
from app.models.mcp_oauth import McpOAuthClient, McpOAuthCode
from app.models.payment import Payment
from app.models.record_link import RecordLink
from app.models.scheduler import SchedulerIntakeItem, SchedulerSource, TimetableBlock
from app.models.sessions import UserSession
from app.models.settings import UserSetting
from app.models.share import WorkspaceShare
from app.models.studio_publication import StudioPublication
from app.models.usage import AiUsage
from app.models.user import User
from app.models.watchlist import WatchlistItem
from app.models.call_approval import CallApproval
from app.models.whatsapp import WhatsAppApproval, WhatsAppChat, WhatsAppMessage
from app.models.workspace import Contact, DeviceToken, Document, Hackathon, Job, Milestone, Notification, Project, Todo
from app.models.workspace_files import WorkspaceFile

__all__ = [
    "AiUsage",
    "BookingLink",
    "Call",
    "Contact",
    "DeviceToken",
    "Document",
    "EveArtifact",
    "EveMemory",
    "EveSchedule",
    "EveSession",
    "EveSkill",
    "FocusSession",
    "Hackathon",
    "IntegrationAccount",
    "Job",
    "McpOAuthClient",
    "McpOAuthCode",
    "Milestone",
    "Notification",
    "Payment",
    "Project",
    "RecordLink",
    "SchedulerIntakeItem",
    "SchedulerSource",
    "StudioPublication",
    "TimetableBlock",
    "Todo",
    "User",
    "UserSession",
    "UserSetting",
    "WatchlistItem",
    "CallApproval",
    "WhatsAppApproval",
    "WhatsAppChat",
    "WhatsAppMessage",
    "WorkspaceFile",
    "WorkspaceShare",
    "generate_uuid",
    "utc_now",
]
