# ADR 0085 — Workspace feedback and reversible actions

## Status

Accepted · 2026-12-03

## Context

The UX audit identified inconsistent handling of loading, connection loss, destructive actions, and first-use flows. A failed refresh could resemble an empty account. A failed or interrupted write could lead to a duplicate when retried. Dashboard preferences needed to accept layout controls while preserving existing visibility and density settings.

## Decision

- Keep request classification at the existing `apiRequest` boundary. Preserve the message, HTTP status, and response detail relied upon by current callers. Assign a category for recovery behavior. Combine caller abort signals with the transport timeout and remove settled GETs from the deduplication map.
- Detect browser connectivity independently of HTTP failure, and revalidate active workspace reads after reconnect. Keep the last successful Scheduler and Gmail data visible during same-view refreshes. Scheduler displays when the timetable was last updated after a failed refresh. Writes are submitted explicitly and are never queued for replay.
- Keep destructive confirmations and Undo feedback in shared UI primitives. Each feature calls its existing API client and changes local records after the server confirms success. For Gmail, store the originating account with the undo action and use Gmail's label modification or untrash endpoint. No mailbox messages are copied to browser storage for recovery.
- Store dashboard order, section, and supported widths in the existing preference record. Normalize older records on read and seed omitted widgets from the current catalog. Use the same order for rendered cards and keyboard movement. Store the Scheduler guide's dismissal per user in browser preferences.
- Route first-time email and Google sign-ins through the existing onboarding route. Use the Todo API for the first task. Keep existing Settings hashes as aliases for their containing category. Put initial English catalogs next to their features and use a development-only pseudo-locale that leaves user data intact.

## Consequences

Workspace surfaces can migrate to the shared states as they are verified. The application needs a reachable server to recover records after a confirmed deletion. Unsaved form state lives in the current view, and an uncertain first-task save sends the user to the queue to verify the result before attempting another creation. Dashboard preferences remain local to each browser.

## Alternatives

An offline write queue would require durable storage, conflict handling, and server idempotency across integrations. Screen-specific errors and delete alerts would repeat the same focus, pending, and recovery behavior. A new dashboard storage key would discard preferences already saved by users.

## References

- [UX audit](../../website/UX_AUDIT.md)
- [Request boundary](../../website/src/lib/request.js)
- [Dashboard preference normalization](../../website/src/dashboard/dashboardConfig.js)
- [Gmail untrash](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.messages/untrash)
