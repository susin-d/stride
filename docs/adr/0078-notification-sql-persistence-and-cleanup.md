# ADR 0078 — Notification SQL Persistence, Device Tokens, and Cleanup

## Status

Accepted

- Date: 2026-11-25
- Deciders: @stride-team
- Tags: `notifications`, `sql`, `push`, `cleanup`

## Context

A system-wide audit of Stride's notification pipelines uncovered several persistence and runtime gaps:
1. `set_notification_doc` (`server/app/db/sql/notifications.py`) ignored `unread` updates because `unread` was not mapped to `Notification.read`, causing `PATCH /notifications/{id}` and `POST /notifications/mark-all-read` to appear to succeed without persisting.
2. `users/{uid}/devices` had no SQL table or handler, falling back to `SqlClient._in_memory_docs` (lost on restart), and invalid FCM token pruning called `doc.reference.delete()` on `SqlSnapshot` (which has no `.reference`).
3. 30-day read notification cleanup in `worker.py` and `cron.py` checked `hasattr(created_at, "timestamp")` on an ISO string and called `doc.reference.delete()`, making cleanup a permanent no-op.
4. `send_call_notification` did not invalidate `workspace:notifications:{uid}` or `workspace:overview:{uid}` caches.

## Decision

- Map `unread` to `Notification.read = not bool(val)` in `server/app/db/sql/notifications.py`.
- Add `DeviceToken` (`device_tokens` table in `sql/schema.sql`, `sql/indexes.sql`, `server/app/models/workspace.py`) and SQL handlers in `server/app/db/sql/devices.py` registered at `(3, "users", "devices")`.
- Extract `cleanup_old_read_notifications()` in `server/app/services/notifications.py` using a bounded SQLAlchemy query on `Notification.read == True` and `Notification.created_at < cutoff`, shared by `worker.py` and `cron.py`.
- Invalidate notification and overview caches in `send_call_notification()`, and delete invalid FCM tokens via `devices_collection(...).document(doc.id).delete()`.
- Enforce WhatsApp `notifications_enabled` in `useWhatsAppSocket.js` and allow background 1-hour calendar reminders in `useCalendarData.js`.

## Consequences

- **Positive:** Read/unread state and FCM device tokens persist in PostgreSQL; 30-day cleanup and invalid-token pruning work without `AttributeError`; call notifications appear immediately without stale cache delay.
- **Negative / Cost:** Requires running `sql/schema.sql` / `sql/indexes.sql` (`CREATE TABLE IF NOT EXISTS device_tokens`) on existing databases.

## Alternatives Considered

| Alternative | Why rejected |
|-------------|--------------|
| Keep `users/{uid}/devices` in-memory | Loses registered push tokens on every server restart and across workers |
| Duplicate cleanup SQL in `worker.py` and `cron.py` | Violates DRY and risks future drift |

## References

- `server/app/db/sql/notifications.py`
- `server/app/db/sql/devices.py`
- `server/app/services/notifications.py`
