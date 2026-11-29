# 0081 — AI Scheduler, Timetable Engine & Unified Multi-Source Intake

- **Status:** Accepted
- **Date:** 2026-11-30

## Context

Stride previously positioned itself as a general "Developer Personal OS" landing on `/app/dashboard`, with a read-only month `CalendarPage`, minimal `todos` (`title`, `due_date` only), and siloed scheduling logic (background extraction only in WhatsApp, manual buttons in Gmail). Moving Stride's core focus to an **AI Scheduler** requires a first-class SQL-backed timetable, task time-blocking attributes, a unified multi-source intake pipeline, and a pluggable connector framework.

## Decision

1. **Stride SQL Master + Opt-In Two-Way Google Sync:** Added `timetable_blocks`, `scheduler_intake_items`, and `scheduler_sources` tables (`sql/schema.sql`, `server/app/models/scheduler.py`) plus scheduling metadata on `todos` (`duration_minutes`, `scheduled_start`, `scheduled_end`, `preferred_window`, `energy_level`, `source`, `source_ref_id`, `auto_scheduled`, `locked`). Google Calendar remains read-only by default (`calendar.readonly`) with opt-in `calendar.events` write-back (`POST /api/v1/scheduler/blocks/{id}/sync-google`).
2. **Deterministic + AI Planner Engine:** Implemented `server/app/services/scheduler/` (`conflicts.py`, `planner.py`) to expand recurring weekly routines, detect overlaps, compute free slots inside user working hours/buffers, pack unscheduled tasks (`POST /api/v1/scheduler/plan` with `dry_run`), and rebalance overdue unlocked tasks (`POST /api/v1/scheduler/rebalance`), exposed to Eve via `plan_timetable`, `rebalance_timetable`, and `find_free_slots`.
3. **Hybrid Triage & Unified Intake:** Implemented `server/app/services/intake/` (`parsers.py`, `extractor.py`, `triage.py`, `sources_scan.py`) supporting Gmail, WhatsApp, Google Chat, Call transcripts, and Quick Drop (`.ics`, `.pdf` via `pypdf`, and multimodal image screenshots via `ai_models`). Passive sources stage into `scheduler_intake_items` with conflict checks unless per-source `auto_apply` is enabled.
4. **Extensible Connectors (`scheduler_sources`):** Added `server/app/services/connectors/` for SSRF-guarded ICS URLs (Outlook/Canvas), encrypted per-user token adapters (Notion, Slack, Discord), and SHA-256-verified inbound webhooks (`/api/v1/scheduler/webhooks/{source_id}`).
5. **Default Home Refocus:** `/app/scheduler` (`SchedulerPage`) and `/app/sources` (`SourcesPage`) now lead the `Home` sidebar group and serve as the default post-login destination.

## Consequences

- Every existing module (`Workspace`, `Jobs`, `Hackathons`, `Compete`, `Mail`, `WhatsApp`, `Chats`, `Calls`) remains intact and feeds deadlines/tasks into one unified timetable.
- `pypdf>=5.0,<6.0` is added to `server/requirements.txt` for PDF syllabus/schedule extraction.
- Existing `todos` and `calendar_events` API contracts remain backward-compatible.

## Alternatives Considered

- **Google Calendar as sole primary store:** Rejected because users without Google Calendar connected or with recurring Stride routines/task blocks need local Postgres persistence.
- **Full native OAuth for Slack/Notion/Discord/Outlook:** Deferred until server-wide OAuth client credentials are provisioned; token/webhook/ICS adapters work immediately per user.
