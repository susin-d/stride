# Stride Context & Project Map

Rules: `AGENTS.md`; build/deploy/security: `docs/OPERATIONS.md`.
Last updated: 2026-12-25 — Payments page: subscription and bill deadlines with reminders.

---

## 1. Overview & Repository Layout

Stride is an AI timetable & task scheduler uniting Gmail, WhatsApp, calendars, Google Chat, calls, Quick Drop and webhooks with workspace modules (projects, jobs, tasks, payments, documents, code IDE, hackathons, contests, EVE AI assistant).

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
├── README.md                 Human setup
├── todo.md                   Planned feature additions (remove once implemented)
├── opencode.json             Preloads AGENTS.md + context.md
├── docker-compose*.yml       Local & VM Docker stacks
└── vercel.json               SPA rewrites + cron (*/15 * * * * → /api/v1/cron/execute-schedules)
```

---

## 2. Frontend (`website/src/`)

**Stack**: React 19, Vite, vanilla CSS design tokens, Monaco Editor, `lucide-react`, landing-scoped Lenis + GSAP.
**Entry & Layout**: `main.jsx` → `App.jsx` (routing via `hooks/useRouter.js`, page registry `appPages.jsx`) → `layouts/AppLayout.jsx`.

### Key Directories
| Path | Contents |
|---|---|
| `components/ui/` | Shared primitives (`PageTemplate` = layout of every `/app` page, `flow` scrolls the page, `fill` has scrolling panes, `nested` for embedded pages; `Modal`, `MailModal`, `ConfirmDialog`, `PageHeader`, `EmptyState`, `FormField`, `CustomDropdown`, `CalendarPicker`, `TabNav`, `SectionHeading`, `SettingsCard`, `MetricCard`, `SearchBar`, `Pagination`, `FilterBar`, `Alert`, `LoadingState`, `Avatar`, `Badge`, `Markdown`, `EveUiBanner`) |
| `components/eve/avatar/` | Dual VRM + Live2D avatar (`EveAvatar`, `EveGlobalCompanion`, `EveInlineAvatar`, `VrmModel`, `Live2DModel`, `EveAvatarProvider`, lip-sync/eye-tracking hooks) |
| `components/calls/` | `CallScreen`, `IncomingCallOverlay`, `CallDialer`, `EveCallCard`, `RecentCallsCard`, `ScheduledCallsSection` |
| `components/whatsapp/` | `WhatsAppChatList` (`WhatsAppChatRow`, `chatFilters.js`), `WhatsAppAvatar`, `conversation/` package (memoised bubbles, `useWhatsAppMedia`, `normalizeChatId` in `utils.js`), `WhatsAppQrModal`, `WhatsAppInfoDrawer` |
| `components/Sidebar.jsx` & `Header.jsx` | Docked sidebar (`72px` collapsed, `180px`–`420px` by drag, `SIDEBAR_WIDTH_KEY`), `.topbar` with theme toggle + `⌘K` search, mobile drawer + `MobileTabBar` |
| `components/StrideLogo.jsx` | Brushstroke "S" mask (`styles/components/brand-mark.css`, `public/logo-mark.png`) |
| `hooks/` | `useAuth`, `useRouter`, `useThemeCustomizer`, `useWorkspaceData`, `useCustomUI`, `useDevices`, `useSyncEvents`, `useAutoUpdater`, `usePersistentState`, `call/` (`useWebRTC`, `useEveVoice`, `useCallCenter`) |
| `lib/` | API clients via `request.js` (`apiRequest`: dedup, 30s/15s cache, concurrency 6, retries, `X-Device-Id`, 401 logout): `authApi`, `eveApi`, `eveAvatarApi`, `eveSpeechApi`, `schedulerApi`, `sourcesApi`, `callsApi`, `reconnectingSocket` (base of `callsSocket` and `whatsappSocket`), `whatsappApi`, `whatsappMedia` (attachment files), `workspaceFilesApi`, `workspaceApi/`, `todosApi`, `milestonesApi`, `paymentsApi`, `documentsApi`, `contactsApi`, `gmailApi`, `googleCalendar`, `googleContacts`, `googleDriveApi`, `githubApi`, `aiModelsApi`, `uiPreferencesApi`, `updatesApi` |
| `pages/` | Route pages (below) + `settings/`, `workspace/`, `projects/`, `contacts/`, `whatsapp/`, `landing/` (`loopsii-*`, `useLoopsiiScroll.js`) |
| `styles/` & `themes/` | `tokens.css`, `base.css`, `utilities.css`, `responsive.css`, `layout-symmetry.css`, `components/`, `pages/`, `themes/{index,dark,void}.css`; `themes/themeApplicator.js` (`THEME_MODES`, `DEFAULT_APPEARANCE`, `applyTheme()`) |
| `config/` & `utils/` | `config/navigation.js`, `config/search/`, `dashboard/dashboardConfig.js`, pure transformers in `utils/` |

### Page & Route Map
| Route | Page | Notes |
|---|---|---|
| `/`, `/login`, `/onboarding`, `/privacy`, `/terms` | Public pages | `LandingPage`, `AuthPage`, `OnboardingPage`, legal pages |
| `/app/scheduler` | `SchedulerPage` | Default home: Day/Week timetable, AI Auto-Plan, Task Queue, Triage Inbox & Quick Drop |
| `/app/sources` | `SourcesPage` | Connected channels, ICS feeds, Notion/Slack/Discord & signed webhooks |
| `/app/dashboard` | `DashboardPage` | Chart tiles (`dashboardConfig` v4, `packTiles` rows, `pages/dashboard/cards/`), `HeadlineStats` totals, inline `TodoWidget` |
| `/app/projects`, `/app/projects/:id` | `ProjectsPage` → `ProjectDetailPage` | Lifecycle phases |
| `/app/jobs` | `JobsPage` | Application timeline chart |
| `/app/hackathons`, `/app/hackathons/:id` | `HackathonsPage` → `HackathonDetailPage` | Sources + manual entry |
| `/app/documents`, `/app/documents/:id` | `DocumentsPage` → `DocumentOpenerPage` | Monaco editor |
| `/app/todo` | `TodoPage` (`pages/todo/`) | List / Board tabs, milestones measured by tasks, a number or a percentage |
| `/app/payments` | `PaymentsPage` (`pages/payments/`) | Subscriptions and bills by deadline, mark as paid, reminders, monthly cost per currency |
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
| `api/router.py` & `api/routes/` | `auth/` (oauth, credentials, password, account, combine, sessions + logout), `workspace/` (jobs, hackathons, projects, notifications, contests, calendar), `whatsapp/` (status, chats, messages, settings, webhook), `eve.py`, `eve_stream.py`, `calls.py`, `calls_twilio.py`, `calls_ws.py`, `whatsapp_ws.py`, `workspace_files.py`, `ai_models.py`, `eve_speech.py`, `gmail.py`, `gmail_schedule.py`, `google_calendar.py`, `google_chat.py`, `google_contacts.py`, `google_drive.py`, `github.py`, `updates.py`, `cron.py`, `health.py`, scheduler/sources routes |
| `core/` | `config.py`, `auth.py` (Bearer `itsdangerous` + 30d/10-LRU `user_sessions`), `errors.py`, `http.py`, `public_http.py` & `public_proxy.py` (addresses users name: public only; the proxy is for the headless browser), `one_time_code.py` (emailed codes), `dependencies.py`, `pagination.py`, `cache/` (Redis/LRU + SWR snapshots, `flight.py` one load per key), `threads.py` (`run_slow`), `rate_limit.py`, `security_headers.py`, `worker.py`, `rls.py`, `app_logging.py` (7-day Docker rotation / serverless stdout), `ws/` |
| `db/` & `models/` | `db/session.py`, `db/migrations/` (automatic migrations: `runner`, `schema_sync`, `indexes`, `steps`), `db/sql/` (`table.py` ownership, soft delete and paging for all tables; one file per entity); `models/` SQLAlchemy models + mixins |
| `repositories/` | One per entity (`users`, `projects`, `jobs`, `todos`, `milestones`, `payments`, `documents`, `contacts`, `calls`, `eve`, `eve_sessions`, `workspace_files/`, `whatsapp`, `account_deletion`, etc.); `user_rows.py` (shared CRUD + RLS), `settings.py`, `integration_accounts.py` |
| `schemas/` | Pydantic request/response models mirroring route groups |
| `services/` | `eve/` (chat, stream, `failover.py`, `schedule_runner.py` claims and runs due schedules, tools, handlers, memories, context), `ai_models/` (one client per provider, `AIServiceError`, fallback order; `key_encryption.py` encrypts users' own keys with the Google OAuth state secret), `prompts.py`, `payments/` (`dates.py` deadlines, `records.py`, `reminders.py`), `speech/`, `twilio/`, `whatsapp/` + `whatsapp_trigger.py`, `oauth/` (google, github), `google_gmail.py`, `web_browsing/`, `embeddings.py` (OpenAI 1536-dim), `ui_preferences.py` |
| `sql/` (repo root) | `extensions.sql` → `schema.sql` → `migrations.sql` → `indexes.sql` |

---

## 4. Key Runtime Behavior & Snapshot Notes

- **EVE latency & streaming**: Memory extraction runs post-`done` on a daemon thread; 30s RAG cache, `MAX_INJECTED_MEMORIES=15`, 5-min session cache, `asyncio.Queue` SSE bridge. `openai_compat` caps `max_tokens` per provider. Voice (`voice_fast.py`) uses Groq 8b-instant + `POST /eve/voice/stream` + Twilio `ConversationRelay`.
- **Eve live replies**: `POST /eve/chat/stream` saves the user's message, sends `{type: session}` first, and runs in a background thread (`live_runs.py`, in-process: one server worker). `GET /eve/chat/stream/{id}?after=N` rejoins it, `POST …/{id}/stop` ends it.
- **WhatsApp data flow**: `whatsapp_chats`/`whatsapp_messages` use `(user_id, id)` keys. `services/whatsapp/`: `incoming.py` (webhook events), `outbound.py` (`store_and_send`; status `sent`/`failed`, retry route), `worker_client.py`, `mapping.py`. Message lists carry only thumbnails; files come from `GET …/messages/{id}/media`. Worker: `internal/webhook/queue.go` sends events in order per user. Read-only routes use `sessions.Existing`. `WHATSAPP_WORKER_SECRET` (from `server/.env`, read by both containers) signs webhooks and is the Bearer token for the worker's `/session/*` routes.
- **Scheduler**: change tasks and blocks through `services/scheduler/task_blocks.py`, which keeps both in step. Working hours, weekdays and all AI-read times use `SchedulerPreferences.zone` (`services/user_time.py`). Eve's calendar events are timetable blocks without a task (`services/eve/calendar_events.py`).
- **Eve schedules**: go through `services/eve_schedules.py`; cron expressions (`core/cron_expression.py`) are in the user's time zone.
- **Payments**: automatic ones move to the next date when read (`current_due_date`), others when marked as paid. `billing_day` brings the 31st back after short months. The worker and cron claim `remind_on` before sending a `payment_due` notification, from 8:00 user time.
- **Source syncs**: calendar events are matched by UID (`services/intake/feed_events.py`), in their own zones (`ics_timezones.py`); chat sources keep the ids they have read (`connectors/seen_messages.py`).
- **Stale lists**: after writing outside a route call `forget_cached_records` (`services/workspace_cache.py`); the app uses `lib/workspaceCache.js`.
- **Approvals**: Eve never messages a contact or dials a number herself. Her tools and `@eve` replies only add a row to `whatsapp_approvals` / `call_approvals` (`services/whatsapp/approvals.py`, `services/twilio/approvals.py`); it goes out when the user approves it (`components/approvals/ApprovalsCard.jsx`). Calls inside the browser ring right away.
- **WhatsApp Eve reply gate**: `services/whatsapp_trigger.py:should_eve_reply` is the sole authority — real chats are answered only on a bounded `@eve` token; in-app `eve` chat answers incoming only.
- **Caching & Health**: Database reads use `asyncio.to_thread` (`IO_THREADS=32`); anything that waits on AI, Twilio, git or mail uses `run_slow` (`SLOW_THREADS=16`). DB pool `DB_POOL_SIZE=10` + `DB_MAX_OVERFLOW=5`, connections pinged after 5s idle (`db/idle_ping.py`); when it stays full, requests get a 503 with `Retry-After`. SWR snapshots refresh in the background; cold misses block on the loader. An unreachable Redis is skipped for 30s (`note_redis_error`). `/health/ready` is zero-I/O liveness.
- **Read-only Eve**: replies that a WhatsApp contact triggers only get `READ_ONLY_TOOL_NAMES` and save no memories.
- **401 means the Stride session ended**: the website signs out on any 401, so problems with Google or an AI key answer 400.
- **Auth**: Bearer `itsdangerous` tokens + Google/GitHub OAuth (web popup + native deep-link `com.stride.app://` / `app.stride.workspace://`). Firebase is only used for FCM push. Password sign-up (`services/signup.py`) makes the account only after the emailed code; its answers and those of the reset never tell who has an account.
- **Live2D uploads** stay zipped; `services/avatar_files.py` serves the files in them.

---

## 5. Known Limitations

- Creating or editing Google Calendar events is not implemented.
- Mail attachments, forwarding, rich text and drafts are not implemented.
- Calls use STUN only; strict NAT needs a TURN relay.
- Terminal commands of the code workspace run as the server's user (`STUDIO_COMMANDS_ENABLED=false` turns them off).
- Before public production release on `stride.susindran.in`, ensure DNS + TLS, Google/GitHub OAuth redirect URIs, Vercel Primary domain and deep-link schemes are set up.

---

## 6. Verification Commands

Frontend and backend checks: `AGENTS.md` §6.

```powershell
./scripts/test-smart.ps1 -Scope all            # skips unchanged scopes; server|website|worker, -PerFile, -Force
docker compose config && curl -i http://localhost/health
```
