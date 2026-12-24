# Stride Context & Project Map

File index for AI agents. Rules: `AGENTS.md`; build/deploy/security: `docs/OPERATIONS.md`.
Last updated: 2026-12-25 — Tasks and timetable blocks stay in step; time zones, source syncs and stale lists fixed.

---

## 1. Overview & Repository Layout

Stride is an AI timetable & task scheduler uniting Gmail, WhatsApp, Google Calendar/ICS, Google Chat, call transcripts, Quick Drop (text/PDF/image/ICS), and webhooks with integrated workspace modules (projects, jobs, tasks, documents, code IDE, hackathons, competitive programming, and EVE AI assistant).

```text
stride/
├── website/                  React 19 + Vite frontend (+ src-tauri/ desktop, android/ Capacitor)
├── server/                   FastAPI backend (Python 3.12, Async SQLAlchemy 2.0, PostgreSQL 16 + pgvector)
├── services/whatsapp-worker/ Go (WhatsMeow) WhatsApp bridge
├── sql/                      Idempotent DB SQL (extensions, schema, migrations, indexes)
├── nginx/                    Reverse proxy (10r/s burst 60, Gzip, 20MB cap, security headers)
├── scripts/                  Build (build-{android,desktop,ota,all}), deploy (vm-deploy), smart tests (test-smart)
├── docs/OPERATIONS.md        Build, deploy, security, and speech provider guide
├── AGENTS.md                 Permanent agent rules & architecture boundaries
├── context.md                This file — current state + file/route index
├── README.md                 Human onboarding & local setup
├── todo.md                   Planned feature additions (remove once implemented)
├── opencode.json             Preloads AGENTS.md + context.md
├── docker-compose*.yml       Local & VM Docker stacks
└── vercel.json               SPA rewrites + cron (*/15 * * * * → /api/v1/cron/execute-schedules)
```

---

## 2. Frontend (`website/src/`)

**Stack**: React 19, Vite, vanilla CSS design tokens, Monaco Editor, `lucide-react`, Framer Motion, landing-scoped Lenis + GSAP.
**Entry & Layout**: `main.jsx` → `App.jsx` (routing via `hooks/useRouter.js`, page registry `appPages.jsx`) → `layouts/AppLayout.jsx`.

### Key Directories
| Path | Contents |
|---|---|
| `components/ui/` | Shared primitives (`PageTemplate` = layout of every `/app` page, `variant="flow"` scrolls the page, `variant="fill"` is viewport-height with scrolling panes, `nested` for pages embedded in another; `Modal`, `MailModal`, `ConfirmDialog`, `PageHeader`, `EmptyState`, `FormField`, `CustomDropdown`, `CalendarPicker`, `TabNav`, `SectionHeading`, `SettingsCard`, `MetricCard`, `SearchBar`, `Pagination`, `FilterBar`, `Alert`, `LoadingState`, `Avatar`, `Badge`, `Markdown`, `EveUiBanner`) |
| `components/eve/avatar/` | Dual VRM + Live2D avatar (`EveAvatar`, `EveGlobalCompanion`, `EveInlineAvatar`, `VrmModel`, `Live2DModel`, `EveAvatarProvider`, lip-sync/eye-tracking hooks) |
| `components/calls/` | `CallScreen`, `IncomingCallOverlay`, `CallDialer`, `EveCallCard`, `RecentCallsCard`, `ScheduledCallsSection` |
| `components/whatsapp/` | `WhatsAppChatList` (`WhatsAppChatRow`, `chatFilters.js`), `WhatsAppAvatar`, `conversation/` package (memoised bubbles, `useWhatsAppMedia`, `normalizeChatId` in `utils.js`), `WhatsAppQrModal`, `WhatsAppInfoDrawer` |
| `components/Sidebar.jsx` & `Header.jsx` | Standard docked full-height sidebar (`72px` collapsed, customizable `180px`–`420px` via drag handle, persisted in `SIDEBAR_WIDTH_KEY`) that pushes page content, full-width docked `.topbar` with Light↔Dark toggle + `⌘K` search, mobile drawer + `MobileTabBar` |
| `components/StrideLogo.jsx` | Brushstroke "S" mask (`styles/components/brand-mark.css`, `public/logo-mark.png`) |
| `hooks/` | `useAuth`, `useRouter`, `useThemeCustomizer`, `useWorkspaceData`, `useCustomUI`, `useDevices`, `useSyncEvents`, `useAutoUpdater`, `usePersistentState`, `call/` (`useWebRTC`, `useEveVoice`, `useCallCenter`) |
| `lib/` | API clients via `request.js` (`apiRequest`: dedup, 30s/15s cache, concurrency 6, retries, `X-Device-Id`, 401 logout): `authApi`, `eveApi`, `eveAvatarApi`, `eveSpeechApi`, `schedulerApi`, `sourcesApi`, `callsApi`, `callsSocket`, `whatsappApi`, `whatsappMedia` (attachment files), `whatsappSocket` (emits `reconnected`), `workspaceFilesApi`, `workspaceApi/`, `todosApi`, `milestonesApi`, `documentsApi`, `contactsApi`, `gmailApi`, `googleCalendar`, `googleContacts`, `googleDriveApi`, `githubApi`, `aiModelsApi`, `uiPreferencesApi`, `updatesApi`, `firebase` |
| `pages/` | Route pages (below) + `settings/`, `workspace/`, `projects/`, `contacts/`, `whatsapp/`, `landing/` (`loopsii-*`, `useLoopsiiScroll.js`) |
| `styles/` & `themes/` | `tokens.css`, `base.css`, `utilities.css`, `responsive.css`, `layout-symmetry.css`, `components/`, `pages/`, `themes/{index,dark,void}.css`; `themes/themeApplicator.js` (`THEME_MODES`, `DEFAULT_APPEARANCE`, `applyTheme()`) |
| `config/` & `utils/` | `config/navigation.js`, `config/search/`, `dashboard/dashboardConfig.js`, pure transformers in `utils/` |

### Page & Route Map
| Route | Page | Notes |
|---|---|---|
| `/`, `/login`, `/onboarding`, `/privacy`, `/terms` | Public pages | `LandingPage` (Loopsii + Lenis/GSAP), `AuthPage`, `OnboardingPage`, legal pages |
| `/app/scheduler` | `SchedulerPage` | Default home: Day/Week timetable, AI Auto-Plan, Task Queue, Triage Inbox & Quick Drop |
| `/app/sources` | `SourcesPage` | Connected channels, ICS feeds, Notion/Slack/Discord & signed webhooks |
| `/app/dashboard` | `DashboardPage` | Chart tiles (`dashboardConfig` v4, `packTiles` rows, `pages/dashboard/cards/`), `HeadlineStats` totals, inline `TodoWidget` |
| `/app/projects`, `/app/projects/:id` | `ProjectsPage` → `ProjectDetailPage` | Lifecycle phases |
| `/app/jobs` | `JobsPage` | Application timeline chart |
| `/app/hackathons`, `/app/hackathons/:id` | `HackathonsPage` → `HackathonDetailPage` | Sources + manual entry |
| `/app/documents`, `/app/documents/:id` | `DocumentsPage` → `DocumentOpenerPage` | Monaco editor |
| `/app/todo` | `TodoPage` (`pages/todo/`) | List / Board (kanban) tabs, milestone cards that filter tasks and track tasks done, a number (300/900) or a percentage |
| `/app/workspace` | `WorkspacePage` | Code IDE + Terminal + Browser |
| `/app/eve` (+ `/chat/<id>`, `/sessions`, `/memory`, `/call`, `/schedules`) | `EvePage` | Chat, sessions, memory, voice, schedules; global `EveGlobalCompanion` dock |
| `/app/compete`, `/app/stats` | `CompetitiveCodingPage`, `StatsPage` | Contests list; coding stats (each its own Opportunities tab) |
| `/app/calls` | `CallsPage` | WebRTC in-app + Twilio PSTN |
| `/app/whatsapp` | `WhatsAppPage` | Chat list + conversation; hooks in `pages/whatsapp/`, pure list updates in `whatsappState.js` |
| `/app/mails` | `MailsPage` | Gmail OAuth inbox + Calendar/Todo/Eve scheduling |
| `/app/chats`, `/app/contacts`, `/app/calendar` | Team/Comms | Team chats, `contacts/` package, Google Calendar + ICS |
| `/app/usage`, `/app/setting`, `/app/themes`, `/app/profile` | Account | AI usage, `settings/` (Profile, Integrations, Sources, Appearance, Account), Themes, Profile |
| `/app/custom/:slug`, `/app/avatar-overlay` | Special | User-defined pages, Tauri desktop avatar overlay |

### Design System (Current)
- **Themes**: Light-first **Loopsii Paper** (`#F4F7FB` canvas + `28px` `#E2E8F0` grid, `#FFFFFF` cards, `#111418` ink), **Drafting Dark** (`#0F131A` canvas, `#1E2633` grid, `#161C26` cards, `#F8FAFC` ink), and preserved **Void Obsidian IDE** (`html.void-theme` in `void.css`/`void-shell.css`).
- **Accents & Fonts**: `--accent-{orange,blue,lime,sage}` + chromatic `--module-*`; zero violet/lavender. Fonts: `Plus Jakarta Sans` (default), `Instrument Serif`, `Caveat`, `JetBrains Mono`.
- **Auto-updates**: `vite` defines `__APP_VERSION__`; desktop (Tauri) + Android + Capgo OTA updaters in `lib/*Updater.js` & Settings → Updates.

---

## 3. Backend (`server/app/`)

**Stack**: FastAPI (Python 3.12), Async SQLAlchemy 2.0, PostgreSQL 16 + pgvector, Redis/LRU cache, `httpx`.
**Entry**: `main.py` `create_app()` — CORS, `/api/v1` router, `/ws/calls`, `/ws/whatsapp`, `/updates` StaticFiles (`server/static/updates`), `ServerBackgroundWorker`.

### Directory Map
| Path | Contents |
|---|---|
| `api/router.py` & `api/routes/` | `auth/` (oauth, credentials, password, account, combine), `workspace/` (jobs, hackathons, projects, notifications, contests, calendar), `whatsapp/` (status, chats, messages, settings, webhook), `eve.py`, `eve_stream.py`, `calls.py`, `calls_twilio.py`, `calls_ws.py`, `whatsapp_ws.py`, `workspace_files.py`, `ai_models.py`, `eve_speech.py`, `gmail.py`, `google_calendar.py`, `google_chat.py`, `google_contacts.py`, `google_drive.py`, `github.py`, `updates.py`, `cron.py`, `health.py`, scheduler/sources routes |
| `core/` | `config.py`, `auth.py` (Bearer `itsdangerous` + 30d/10-LRU `user_sessions`), `errors.py`, `http.py`, `dependencies.py`, `pagination.py`, `cache/` (Redis/LRU + SWR snapshots, `flight.py` one load per key), `threads.py` (`run_slow`), `rate_limit.py`, `security_headers.py`, `worker.py`, `rls.py`, `app_logging.py` (7-day Docker rotation / serverless stdout), `ws/` |
| `db/` & `models/` | `db/session.py`, `db/migrations/` (automatic migrations: `runner`, `schema_sync`, `indexes`, `steps`), `db/sql/` (`table.py` ownership, soft delete and paging for all tables; one file per entity); `models/` SQLAlchemy models + mixins |
| `repositories/` | One per entity (`users`, `projects`, `jobs`, `todos`, `milestones`, `documents`, `contacts`, `calls`, `eve`, `eve_sessions`, `workspace_files`, `whatsapp`, `account_deletion`, etc.); `user_rows.py` (shared CRUD + RLS), `settings.py`, `integration_accounts.py` |
| `schemas/` | Pydantic request/response models mirroring route groups |
| `services/` | `eve/` (chat, stream, tools, handlers, memories, context), `ai_models/` (OpenAI, Anthropic, Gemini, Ollama, OpenRouter, OpenCode + `AIServiceError` / fallback order; `key_encryption.py` encrypts users' own keys with the Google OAuth state secret), `prompts.py`, `speech/` (Groq Whisper, Google TTS, OpenRouter Fish), `twilio/`, `whatsapp/` + `whatsapp_trigger.py`, `oauth/` (google, github), `google_gmail.py`, `web_browsing/`, `embeddings.py` (OpenAI 1536-dim), `ui_preferences.py` |
| `sql/` (repo root) | `extensions.sql` → `schema.sql` → `migrations.sql` → `indexes.sql` |

---

## 4. Key Runtime Behavior & Snapshot Notes

- **EVE latency & streaming**: Memory extraction runs post-`done` on a daemon thread; 30s RAG cache, `MAX_INJECTED_MEMORIES=15`, 5-min session cache, `asyncio.Queue` SSE bridge. `openai_compat` caps `max_tokens` per provider, retries halved on quota, then falls back. Default provider is `openrouter/free`. Voice fast-path (`voice_fast.py`) uses Groq 8b-instant + `POST /eve/voice/stream` + Twilio `ConversationRelay`.
- **Eve live replies**: `POST /eve/chat/stream` saves the user's message, sends `{type: session}` first, and runs in a background thread (`live_runs.py`, in-process: one server worker). `GET /eve/chat/stream/{id}?after=N` rejoins it, `POST …/{id}/stop` ends it; closing the connection does not.
- **WhatsApp data flow**: `whatsapp_chats`/`whatsapp_messages` use `(user_id, id)` keys. `services/whatsapp/`: `incoming.py` (webhook events), `outbound.py` (`store_and_send`; status `sent`/`failed`, retry route), `worker_client.py`, `mapping.py`. Message lists carry only thumbnails; files come from `GET …/messages/{id}/media`. Worker: `internal/webhook/queue.go` sends events in order per user, with retries; `SendWhenReady` prepares files and avatars in the background. Session databases use WAL; read-only routes use `sessions.Existing`, which creates nothing. `WHATSAPP_WORKER_SECRET` (from `server/.env`, read by both containers) signs webhooks and is the Bearer token for the worker's `/session/*` routes.
- **Scheduler**: change tasks and blocks through `services/scheduler/task_blocks.py`, which keeps both in step. Working hours and weekdays use `SchedulerPreferences.zone` (reported by the browser). Eve's calendar events are timetable blocks without a task (`services/eve/calendar_events.py`).
- **Source syncs**: calendar events are matched by UID (`services/intake/feed_events.py`); chat sources keep the ids they have read (`connectors/seen_messages.py`).
- **Stale lists**: after writing outside a route call `forget_cached_records` (`services/workspace_cache.py`); the app uses `lib/workspaceCache.js`. Dashboard totals = loaded items + `dashboard/overflow.js`.
- **Approvals**: Eve never messages a contact or dials a number herself. Her tools and `@eve` replies only add a row to `whatsapp_approvals` / `call_approvals` (`services/whatsapp/approvals.py`, `services/twilio/approvals.py`, shared SQL in `db/sql/approvals.py`); it goes out when the user approves it (`POST /whatsapp|calls/approvals/{id}/approve`, card `components/approvals/ApprovalsCard.jsx`, mounted in `App.jsx`). Calls inside the browser ring right away, because the user answers them.
- **WhatsApp Eve reply gate**: `services/whatsapp_trigger.py:should_eve_reply` is the sole authority — real chats are answered only on a bounded `@eve` token; in-app `eve` chat answers incoming only; Eve never replies to herself.
- **Caching & Health**: Database reads use `asyncio.to_thread` (`IO_THREADS=32`); anything that waits on AI, Twilio, git or mail uses `run_slow` (`SLOW_THREADS=16`) so it cannot hold them up. DB pool `DB_POOL_SIZE=10` + `DB_MAX_OVERFLOW=5`, connections pinged after 5s idle (`db/idle_ping.py`); when it stays full, requests get a 503 with `Retry-After`. SWR snapshot reads refresh stale data in background, while cold misses block on the loader (never return false empty lists). An unreachable Redis is skipped for 30s (`note_redis_error`). `/health` runs bounded probes (DB, cache, WhatsApp, workspace); `/health/ready` is zero-I/O liveness.
- **Workspace UX**: First-load skeletons, retry controls, stale records preserved on refresh failure, reconnect refresh, and soft-delete Undo (Gmail undo uses account-scoped untrash/label changes).
- **Auth**: Bearer `itsdangerous` tokens + Google/GitHub OAuth (web popup + native deep-link `com.stride.app://` / `app.stride.workspace://`). Firebase is only used for FCM push notifications, never sessions or storage.

---

## 5. Known Limitations

- Creating or editing Google Calendar events is not implemented.
- Mail attachments, forwarding, rich-text composition, and drafts are not implemented.
- Calls use STUN only — a TURN relay is needed behind strict NAT.
- Before public production release on `stride.susindran.in`, ensure DNS + TLS, Google/GitHub OAuth redirect URIs, Vercel Primary domain and native deep-link schemes are provisioned.

---

## 6. Verification Commands

```powershell
# Frontend (website/)
npm run lint && npm run build && npm test

# Backend (server/)
.\.venv\Scripts\python.exe -m pytest tests -q

# Smart test runner (root) — skips unchanged scopes
./scripts/test-smart.ps1 -Scope all            # server|website|worker, -PerFile, -Force

# Docker (root)
docker compose config && curl -i http://localhost/health
```
