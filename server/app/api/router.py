from fastapi import APIRouter

from app.api.routes import (
    ai_models,
    auth,
    booking,
    bootstrap,
    call_approvals,
    calls,
    calls_twilio,
    coding_stats,
    competitive_coding_profile,
    contacts,
    cron,
    documents,
    email,
    eve,
    eve_artifacts,
    eve_attachments,
    eve_avatar,
    eve_instructions,
    eve_memory_settings,
    eve_schedules,
    eve_skills,
    eve_speech,
    eve_stream,
    focus,
    gmail,
    gmail_drafts,
    gmail_schedule,
    google_calendar,
    google_contacts,
    google_drive,
    github,
    google_chat,
    health,
    intake,
    links,
    mcp,
    mcp_connections,
    mcp_oauth,
    milestones,
    notifications,
    payments,
    portability,
    scheduler,
    shares,
    sources,
    studio,
    todos,
    trash,
    two_factor,
    ui_preferences,
    updates,
    usage,
    watchlist,
    whatsapp,
    workspace,
    workspace_files,
)

api_router = APIRouter()
api_router.include_router(whatsapp.router, tags=["WhatsApp integration"])
api_router.include_router(ai_models.router, tags=["AI models settings"])
api_router.include_router(auth.router, tags=["auth"])
api_router.include_router(bootstrap.router, tags=["bootstrap"])
api_router.include_router(booking.router, tags=["booking links"])
# Before calls: its /calls/{call_id} would also match /calls/approvals.
api_router.include_router(call_approvals.router, tags=["calls"])
api_router.include_router(calls.router, tags=["calls"])
api_router.include_router(calls_twilio.router, tags=["calls"])
api_router.include_router(contacts.router, tags=["contacts"])
api_router.include_router(cron.router, tags=["cron serverless jobs"])
api_router.include_router(email.router, tags=["email"])
api_router.include_router(health.router, tags=["health"])
api_router.include_router(notifications.router, tags=["notifications"])
api_router.include_router(documents.router, tags=["documents"])
api_router.include_router(eve.router, tags=["Eve AI assistant"])
api_router.include_router(eve_stream.router, tags=["Eve AI assistant"])
api_router.include_router(focus.router, tags=["focus timer"])
api_router.include_router(eve_schedules.router, tags=["Eve automated schedules"])
api_router.include_router(eve_attachments.router, tags=["Eve attachments"])
api_router.include_router(eve_artifacts.router, tags=["Eve documents and presentations"])
api_router.include_router(eve_skills.router, tags=["Eve skills"])
api_router.include_router(eve_instructions.router, tags=["Eve custom instructions"])
api_router.include_router(eve_memory_settings.router, tags=["Eve memory settings"])
api_router.include_router(eve_speech.router, tags=["Eve speech settings"])
api_router.include_router(eve_avatar.router, tags=["Eve avatar"])
api_router.include_router(gmail.router, tags=["Gmail integration"])
api_router.include_router(gmail_drafts.router, tags=["Gmail integration"])
api_router.include_router(gmail_schedule.router, tags=["Gmail integration"])
api_router.include_router(
    competitive_coding_profile.router,
    tags=["competitive coding settings"],
)
api_router.include_router(google_drive.router, tags=["Google Drive integration"])
api_router.include_router(coding_stats.router, tags=["competitive coding stats"])
api_router.include_router(github.router, tags=["GitHub integration"])
api_router.include_router(
    google_calendar.router,
    tags=["Google Calendar integration"],
)
api_router.include_router(
    google_contacts.router,
    tags=["Google Contacts integration"],
)
api_router.include_router(
    google_chat.router,
    tags=["Google Chat integration"],
)
api_router.include_router(todos.router, tags=["todos"])
api_router.include_router(trash.router, tags=["trash"])
api_router.include_router(two_factor.router, tags=["two-factor auth"])
api_router.include_router(links.router, tags=["links"])
api_router.include_router(mcp_connections.router, tags=["MCP connections"])
api_router.include_router(mcp.router, tags=["MCP server"])
api_router.include_router(mcp_oauth.router, tags=["MCP OAuth"])
api_router.include_router(milestones.router, tags=["milestones"])
api_router.include_router(payments.router, tags=["payments"])
api_router.include_router(portability.router, tags=["data portability"])
api_router.include_router(watchlist.router, tags=["watchlist"])
api_router.include_router(scheduler.router, tags=["AI scheduler & timetable"])
api_router.include_router(shares.router, tags=["workspace sharing"])
api_router.include_router(intake.router, tags=["AI scheduler intake"])
api_router.include_router(sources.router, tags=["AI scheduler sources"])
api_router.include_router(studio.router, tags=["Studio builder"])
api_router.include_router(workspace.router, tags=["workspace data"])
api_router.include_router(workspace_files.router, tags=["workspace files"])
api_router.include_router(ui_preferences.router, tags=["UI preferences"])
api_router.include_router(usage.router, tags=["usage"])
api_router.include_router(updates.router, prefix="/updates", tags=["updates"])

