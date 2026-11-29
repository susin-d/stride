# ADR 0079 — Gmail OAuth Integration (Replacing Schedulable Email Webhook)

## Status

Accepted — Supersedes [ADR-0070](0070-schedulable-email-webhook-and-mail-redesign.md)

- Date: 2026-11-29
- Deciders: @susin
- Tags: `gmail`, `oauth`, `integrations`, `mail`

## Context

[ADR-0070](0070-schedulable-email-webhook-and-mail-redesign.md) replaced Gmail OAuth with a manual `POST /api/webhooks/schedulable-email` endpoint expecting external pushes from Google Workspace Studio. In practice, users want direct, self-contained Gmail access inside Stride without setting up external webhook pipelines, and need to read, search, reply to, archive, and trash emails alongside scheduling them to Calendar, Todo, and Eve.

## Decision

Replace the manual webhook ingestion pipeline with a server-side Gmail OAuth 2.0 integration following the same pattern as Google Calendar, Contacts, and Drive (`integrations/gmail`):

- **Config (`server/app/core/config.py`)**: Add `google_gmail_oauth_callback_url` (`GOOGLE_GMAIL_OAUTH_CALLBACK_URL`).
- **Service (`server/app/services/google_gmail.py`)**: Request `openid email profile https://www.googleapis.com/auth/gmail.modify` scope; implement Gmail REST helpers for listing, reading, sending/replying, modifying labels (archive, star, read/unread), trashing, and listing labels.
- **Routes (`server/app/api/routes/gmail.py`)**: Expose `/integrations/gmail/{authorize,callback,accounts,disconnect,messages,send,labels,schedule-todo,schedule-eve}` with encrypted token storage and automatic 401 refresh.
- **Frontend (`website/src/lib/gmailApi.js`, `MailsPage.jsx`, `GmailSection.jsx`)**: Redesign MailsPage into a split-pane Gmail inbox client with search, pagination, full body rendering, reply composer, archive/star/trash actions, and Calendar/Todo/Eve scheduling. Replace the Settings webhook card with Gmail OAuth account management.
- **Cleanup**: Remove `webhooks.py`, `schedulable_mail.py`, `schedulable_email.py`, `schedulable_emails.py`, `SchedulableEmail` model, `schedulableMailApi.js`, and client-side Gmail token caching (`firebase.js`, `GMAIL_*` storage keys).

## Consequences

- **Positive:** Self-contained Gmail inbox inside Stride; encrypted server-side refresh tokens; no external Google Workspace Studio setup required.
- **Negative / Cost:** Requires `https://www.googleapis.com/auth/gmail.modify` sensitive scope on Google Cloud OAuth consent screen; external `POST /api/webhooks/schedulable-email` callers are removed.

## Alternatives Considered

| Alternative | Why rejected |
|-------------|--------------|
| Keep webhook alongside Gmail OAuth | Adds dual code paths and UI complexity for a deprecated ingestion flow |
| `gmail.readonly` only | User needs reply, archive, star, and trash actions directly from Stride |
