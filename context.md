# Stride Context & Project Map

Rules: `AGENTS.md`; build/deploy/security: `docs/OPERATIONS.md`.
Last updated: 2027-01-02 — Added Trash UI + 30-day purge, two-way Google Calendar events, Gmail drafts/attachments/forward/HTML, WebRTC TURN relay, Studio Docker sandbox mode, recurring tasks/subtasks/details, Focus timer sessions, timetable reminders & quiet hours, public booking links, multi-user sharing, TOTP 2FA, workspace export/import, offline mutation queue, and AI cost/budget caps.

---

## 1. Overview & Repository Layout

AI timetable & task scheduler with workspace modules and the EVE AI assistant.

```text
stride/
├── website/            React + Vite, Tauri, Capacitor
├── server/             FastAPI
├── services/whatsapp-worker/  Go WhatsMeow bridge
├── sql/                Manual database setup
├── nginx/              Reverse proxy
├── scripts/            Build, deploy, and test commands
└── docs/OPERATIONS.md  Build, deploy, and security
```

---

## 2. Frontend (`website/src/`)

**Stack**: React 19, Vite, vanilla CSS design tokens, Monaco Editor, `lucide-react`.
**Entry & Layout**: `main.jsx` → `App.jsx` (routing via `hooks/useRouter.js`, page registry `appPages.jsx`) → `layouts/AppLayout.jsx`.

### Key Directories
| Path | Contents |
|---|---|
| `components/ui/` | Shared primitives (see `AGENTS.md` §4). `PageTemplate` provides flow, fill and nested layouts. |
| `components/eve/avatar/` | VRM + Live2D avatar |
| `components/eve/results/` | What Eve made, beside the chat: `openResult` (what is open), `ResultPanel`, `ArtifactPanel`, `ProjectPanel` with live preview & `PublishModal` (subdomain publishing), `BuildPlanCard` |
| `components/calls/` | `CallScreen`, `IncomingCallOverlay`, `CallDialer`, cards of the Calls page |
| `components/links/` | `LinkedRecords` panel (+ `LinkPicker`, `linkKinds.js`) on project and hackathon pages and in the edit dialogs of other records; `hooks/useRecordFromUrl` opens `?record=<id>` |
| `components/whatsapp/` | `WhatsAppChatList`, `WhatsAppAvatar`, `conversation/` package, `WhatsAppQrModal`, `WhatsAppInfoDrawer` |
| `components/Sidebar.jsx` & `Header.jsx` | Docked sidebar, `.topbar` with theme toggle + `⌘K` search, mobile drawer + `MobileTabBar`, floating `EveOverlayAssistant` (`Alt+E`) |
| `components/StrideLogo.jsx` | Brushstroke "S" mask |
| `hooks/` | `useAuth`, `useRouter`, `useThemeCustomizer`, `useWorkspaceData`, `useCustomUI`, `useDevices`, `useSyncEvents`, `usePushNotifications`, `useAutoUpdater`, `usePersistentState`, `call/` (`useWebRTC`, `useEveVoice`, `useCallCenter`) |
| `lib/` | API clients via `request.js` (`apiRequest`: dedup, per-path TTL cache, session-scoped SWR snapshots in `sessionCache.js`, CORS-simple public GETs, retries, 401 logout): `authApi`, `bootstrapApi`, `eveApi`, `eveSkillsApi`, `eveArtifactsApi`, `eveAttachmentsApi`, `studioApi`, `eveAvatarApi`, `eveSpeechApi`, `schedulerApi`, `sourcesApi`, `callsApi`, `reconnectingSocket`, `whatsappApi`, `whatsappMedia`, `workspaceFilesApi`, `workspaceApi/`, `todosApi`, `milestonesApi`, `paymentsApi`, `linksApi`, `mcpApi`, `documentsApi`, `contactsApi`, `gmailApi`, `googleCalendar`, `googleContacts`, `googleDriveApi`, `githubApi`, `aiModelsApi`, `uiPreferencesApi`, `updatesApi` |
| `pages/` | Route pages (below) + `settings/`, `workspace/`, `projects/`, `contacts/`, `whatsapp/`, `landing/` |
| `styles/` & `themes/` | `tokens.css`, `base.css`, `utilities.css`, `responsive.css`, `layout-symmetry.css`, `components/`, `pages/`, `themes/{index,dark,void}.css`; `themes/themeApplicator.js` |
| `config/` & `utils/` | `config/navigation.js`, `config/search/`, `dashboard/dashboardConfig.js`, pure transformers in `utils/` |

### Page & Route Map
| Route | Page | Notes |
|---|---|---|
| `/`, `/login`, `/onboarding`, `/privacy`, `/terms`, `/mcp/authorize` | Public pages | Landing, auth, onboarding, legal, `McpAuthorizePage` (OAuth 2.1 consent) |
| `/scheduler` | `SchedulerPage` | Default home: Day/Week timetable, AI Auto-Plan, Task Queue, Triage Inbox & Quick Drop |
| `/sources` | `SourcesPage` | Connected channels, ICS feeds, Notion/Slack/Discord & signed webhooks |
| `/dashboard` | `DashboardPage` | Fill layout with cards in `pages/dashboard/cards/` and `TodoWidget` |
| `/projects`, `/projects/:id` | `ProjectsPage` → `ProjectDetailPage` | Lifecycle phases |
| `/jobs` | `JobsPage` | Application timeline chart |
| `/hackathons`, `/hackathons/:id` | `HackathonsPage` → `HackathonDetailPage` | Sources + manual entry |
| `/documents`, `/documents/:id` | `DocumentsPage` → `DocumentOpenerPage` | Monaco editor |
| `/todo` | `TodoPage` (`pages/todo/`) | List / Board tabs, milestones measured by tasks, a number or a percentage |
| `/payments` | `PaymentsPage` (`pages/payments/`) | Subscriptions and bills by deadline, mark as paid, reminders, monthly cost per currency |
| `/watchlist`, `/watchlist/:id`, `/watchlist/{person,network}/:id` | `WatchlistPage` → `WatchlistDetailPage` / `WatchlistEntityPage` | Filtered search, episode milestones, full details, and creator/network catalogs |
| `/workspace` | `WorkspacePage` | Code IDE + Terminal + Browser |
| `/eve` (+ `/chat/<id>`, `/sessions`, `/skills`, `/memory`, `/call`, `/schedules`) | `EvePage` | Chat (`pages/eve/useEveChat.js`) and a tab each; global `EveGlobalCompanion` dock |
| `/compete`, `/stats` | `CompetitiveCodingPage`, `StatsPage` | Contests list; coding stats (each its own Opportunities tab) |
| `/calls` | `CallsPage` | WebRTC in-app + Twilio PSTN |
| `/whatsapp` | `WhatsAppPage` | Chat list + conversation |
| `/mails` | `MailsPage` | Gmail OAuth inbox + Calendar/Todo/Eve scheduling |
| `/chats`, `/contacts`, `/calendar` | Team/Comms | Team chats, `contacts/` package, Google Calendar + ICS |
| `/usage`, `/setting`, `/trash`, `/themes`, `/profile` | Account | AI usage + budget caps, `settings/`, `TrashPage` (30-day restore/purge), Themes, Profile |
| `/custom/:slug`, `/avatar-overlay` | Special | User-defined pages, Tauri desktop avatar overlay |

### Design System (Current)
- **Themes**: Light-first **Loopsii Paper** (light canvas, white cards), **Drafting Dark** (`html.dark-theme`), **Void Obsidian IDE** (`html.void-theme` in `void.css`/`void-shell.css`).
- **Accents & Fonts**: `--accent-{orange,blue,lime,sage}` + chromatic `--module-*`.
- **Auto-updates**: desktop, Android and Capgo OTA in `lib/*Updater.js`.

---

## 3. Backend (`server/app/`)

**Stack**: FastAPI (Python 3.12), Async SQLAlchemy 2.0, PostgreSQL 16 + pgvector, Redis/LRU, `httpx`.
**Entry**: `main.py` `create_app()` — CORS, `/api/v1` router, `/ws/calls`, `/ws/whatsapp`, `/updates` StaticFiles (`server/static/updates`), `ServerBackgroundWorker`.

### Directory Map
| Path | Contents |
|---|---|
| `api/router.py` & `api/routes/` | `auth/` (oauth, credentials, password, account, combine, sessions + logout), `bootstrap.py` (`/bootstrap`, `/approvals`), `workspace/` (jobs, hackathons, projects, notifications, contests, calendar, overview incl. payments), `whatsapp/` (status, chats, messages, settings, webhook), `eve.py`, `eve_stream.py`, `calls.py`, `calls_*.py`, `whatsapp_ws.py`, `workspace_files.py`, `ai_models.py`, `eve_speech.py`, `gmail*.py`, `google_*.py`, `github.py`, `updates.py`, `cron.py`, `mcp.py`, `mcp_oauth.py` (`/.well-known/oauth-*` + `/mcp/oauth/*`), `health.py`, scheduler/sources routes |
| `core/` | `config.py`, `auth.py` (Bearer `itsdangerous` + 30d/10-LRU `user_sessions`), `errors.py`, `http.py`, `public_http.py`, `one_time_code.py`, `dependencies.py`, `pagination.py`, `cache/` (Redis/LRU, SWR, single flight), `threads.py` (`run_slow`), `rate_limit.py`, `security_headers.py`, `worker.py`, `rls.py`, `app_logging.py`, `ws/` |
| `db/` & `models/` | `db/session.py`, `db/migrations/` (automatic migrations: `runner`, `schema_sync`, `indexes`, `steps`), `db/sql/` (`table.py`; one file per entity); `models/` SQLAlchemy models + mixins |
| `repositories/` | One per entity (`users`, `projects`, `jobs`, `todos`, `milestones`, `payments`, `record_links`, `documents`, `contacts`, `calls`, `eve`, `eve_sessions`, `workspace_files/`, `whatsapp`, `account_deletion`, etc.); `user_rows.py` (shared CRUD + RLS), `settings.py`, `integration_accounts.py` |
| `schemas/` | Pydantic request/response models mirroring route groups |
| `services/` | `eve/` (chat, stream, `failover.py`, `schedule_runner.py` claims and runs due schedules, tools, handlers, memories, context), `ai_models/` (one client per provider, `AIServiceError`, fallback order; `key_encryption.py` encrypts users' own keys with the Google OAuth state secret), `artifacts/` (`store.py` versions, `slide_design.py`, `docx_export.py`, `pptx_export.py`), `prompts/`, `speech/`, `twilio/`, `whatsapp/` + `whatsapp_trigger.py`, `oauth/` (google, github), `google_gmail.py`, `web_browsing/`, `embeddings.py`, `ui_preferences.py` |
| `sql/` (repo root) | `extensions.sql` → `schema.sql` → `migrations.sql` → `indexes.sql` |

---

## 4. Key Runtime Behavior & Snapshot Notes

- **EVE latency & streaming**: Memory extraction runs post-`done` on a daemon thread; 30s RAG cache, `MAX_INJECTED_MEMORIES=15`, 5-min session cache, `asyncio.Queue` SSE bridge. Voice (`voice_fast.py`): Groq 8b-instant, `POST /eve/voice/stream`, Twilio `ConversationRelay`.
- **Eve live replies**: `POST /eve/chat/stream` saves the user's message, sends `{type: session}` first, and runs in a thread (`live_runs.py`; one server worker). `GET …/{id}?after=N` rejoins it, `POST …/{id}/stop` ends it. `services/eve/chat_history.py` decides what the model gets (the newest 120k characters) and what is saved (also tool steps and attached text).
- **Skills**: built-in ones are in `services/prompts/skills.py`, own ones in `eve_skills`; `services/eve/skills.py` joins them. Chosen by the user (`skill_id`, `/command`) or loaded by Eve (`use_skill`).
- **Eve's files**: `eve_artifacts` keeps the content (Markdown with `sources`, slides, or code) and the last 10 versions; Word and PowerPoint files are made on download, PDF through the print dialog. HTML pages run in `SandboxFrame` with storage from `services/sandboxed_page.py`; a selected passage goes to Eve as an attachment.
- **Eve chats**: `temporary` on `/eve/chat/stream` saves nothing, withholds `remember_memory` and skips auto-memory; custom instructions (`services/eve/custom_instructions.py`) go into every chat except read-only replies to other people.
- **Attachments**: `services/attachments.py` reads PDF, Word, PowerPoint and CSV for `POST /eve/attachments`; tables are kept in the workspace under `uploads/` for `analyze_table` (`services/tables/`: fixed operations, never code from a model).
- **Websites (Studio)**: Eve writes files only after the user approved the plan on `BuildPlanCard`; she has no tool for that. Agents may use any framework (HTML/CSS/JS, React, Vue, Svelte, Next.js static export, Astro, etc.); `POST /studio/projects/{id}/build` auto-detects npm/pnpm/yarn builds, previews rewrite root-relative paths on path URLs and support SPA routing, and `POST /studio/projects/{id}/publish` publishes to unique subdomains (`studio_publications`, `STUDIO_PUBLISH_DOMAIN`, `/api/v1/studio/sites/{slug}/`). Previews and published sites run in a CSP `sandbox`; headers in `core/security_headers.py` and `nginx.conf` stay alike.
- **WhatsApp data flow**: `whatsapp_chats`/`whatsapp_messages` use `(user_id, id)` keys. `services/whatsapp/`: `incoming.py` (webhook events), `outbound.py` (`store_and_send`; status `sent`/`failed`, retry route), `worker_client.py`, `mapping.py`. Read-only routes use `sessions.Existing`. `WHATSAPP_WORKER_SECRET` (from `server/.env`, read by both containers) signs webhooks and is the Bearer token for the worker's `/session/*` routes.
- **Scheduler**: change tasks and blocks through `services/scheduler/task_blocks.py`, which keeps both in step. Working hours, weekdays and all AI-read times use `SchedulerPreferences.zone` (`services/user_time.py`). Eve's calendar events are timetable blocks without a task (`services/eve/calendar_events.py`).
- **Eve schedules**: go through `services/eve_schedules.py`; cron expressions (`core/cron_expression.py`) are in the user's time zone.
- **Payments**: automatic ones move to the next date when read (`current_due_date`), others when marked as paid. `billing_day` brings the 31st back after short months. The worker and cron claim `remind_on` before sending a `payment_due` notification, from 8:00 user time.
- **Watchlist**: `/api/v1/watchlist` stores titles (including `episodes_watched` / `total_episodes` milestones for series) in `watchlist_items`. Its `/search` endpoint uses `services/watchlist_catalog.py`, `/recommendations` uses `services/watchlist_recommendations.py`, `/details` uses `services/watchlist_details.py`, and `/entity/{person,network}/{id}` uses `services/watchlist_entities.py`, all powered by server env `TMDB_READ_ACCESS_TOKEN`.
- **Linked records**: `record_links` holds one row per pair, without a direction; `repositories/record_links.py` lists the linkable kinds. A project with linked tasks (or milestones with tasks) gets its progress from them in `ProjectRepository`.
- **Source syncs**: calendar events are matched by UID (`services/intake/feed_events.py`), in their own zones (`ics_timezones.py`); chat sources keep the ids they have read (`connectors/seen_messages.py`).
- **Stale lists**: after writing outside a route call `forget_cached_records` (`services/workspace_cache.py`); the app uses `lib/workspaceCache.js`.
- **Approvals**: Eve never messages a contact or dials a number herself. Her tools and `@eve` replies only add a row to `whatsapp_approvals` / `call_approvals` (`services/whatsapp/approvals.py`, `services/twilio/approvals.py`); it goes out when the user approves it (`components/approvals/ApprovalsCard.jsx`).
- **WhatsApp Eve reply gate**: `services/whatsapp_trigger.py:should_eve_reply` is the sole authority — real chats are answered only on a bounded `@eve` token; in-app `eve` chat answers incoming only.
- **Caching & Health**: Database reads use `asyncio.to_thread` (`IO_THREADS=32`); anything that waits on AI, Twilio, git or mail uses `run_slow` (`SLOW_THREADS=16`). A full DB pool answers 503 with `Retry-After`. `/health/ready` is zero-I/O liveness.
- **Read-only Eve**: replies that a WhatsApp contact triggers only get `READ_ONLY_TOOL_NAMES`, never see `PRIVATE_RESOURCES` (contacts, payments; `services/eve/visibility.py`) and save no memories.
- **401 means the Stride session ended**: the website signs out on any 401, so problems with Google or an AI key answer 400.
- **Auth**: Bearer tokens and Google/GitHub OAuth (web popup, native deep links). Firebase handles FCM push. Password signup requires an emailed code (`services/signup.py`).
- **MCP server**: `POST /api/v1/mcp` (stateless) offers a subset of Eve's tools (`services/mcp/tools.py`). Its 90-day tokens (Settings → Integrations) open nothing else; they are `user_sessions` rows.
- **Live2D uploads** stay zipped; `services/avatar_files.py` serves the files in them.

---

## 5. Known Limitations

- Studio terminal runs as the host server user unless `STUDIO_SANDBOX_MODE=docker` is configured (or `STUDIO_COMMANDS_ENABLED=false` disables it).
- WebRTC calls require `TURN_URLS` + (`TURN_SECRET` or `TURN_USERNAME`/`TURN_CREDENTIAL`) configured for strict NAT traversal.

---

## 6. Verification Commands

Frontend and backend checks: `AGENTS.md` §6.

```powershell
./scripts/test-smart.ps1 -Scope all            # skips unchanged scopes; server|website|worker, -PerFile, -Force
docker compose config && curl -i http://localhost/health
```
