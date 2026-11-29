# PROJECT_MAP.md

> **Agent fast-path (read this first — 0 tool calls via `opencode.json` `instructions`).** This is the file index. Use the tables below to locate 1–2 target files, then `Grep` with `include` and `Read` only those. Do **not** `Glob **/*` or scan the tree. For current implementation state see `context.md` (Tier 2, conditional); for history see `CHANGELOG.md`.

---

## Top-Level Structure

```text
stride/
├── website/          React 19 + Vite frontend (monochrome design system, White + Dark modes only)
├── server/           FastAPI Python backend (SQLAlchemy 2.0 + PostgreSQL 16 + pgvector)
├── services/         Microservices
│   └── whatsapp-worker/   Go (WhatsMeow) WhatsApp bridge
├── nginx/            Reverse proxy config (10r/s burst 60, Gzip, 20MB cap)
├── sql/              Canonical DB schema + migrations + indexes
├── scripts/          Build (build-*) + test (test-smart) scripts
├── docs/             Guides: BUILD.md, DEPLOY.md, SPEECH_PROVIDERS.md
│   └── adr/          Architecture Decision Records (0001–0058 + _template + README)
├── AGENTS.md         Permanent agent rules (no sub-agents, context.md, ADRs)
├── ARCHITECTURE.md   Durable architecture: layering, truth, ownership, canonicals
├── CODEBASE_AUDIT.md Archived Phase-1 audit + the 0043–0046 refactor outcome
├── README.md         Human onboarding: stack, local setup, verification
├── SECURITY.md       Hardening history, required prod env, scan commands
├── context.md        Living project snapshot (current state only)
├── CHANGELOG.md      History log (moved from context.md)
├── PROJECT_MAP.md    This file — agent fast-path index
├── opencode.json     Preloads AGENTS.md + PROJECT_MAP.md via instructions
└── docker-compose.yml
```

---

## Frontend (`website/`)

**Stack**: React 19, Vite, Vanilla CSS (monochrome tokens, White/Dark modes), Monaco Editor, lucide-react, Framer Motion

### Key Directories

| Path | Purpose |
|------|---------|
| `src/components/ui/` | Shared primitives: Modal, Badge, PageHeader, EmptyState, CustomDropdown, FilterBar, SearchBar, Pagination, etc. |
| `src/components/calls/` | CallScreen, IncomingCallOverlay |
| `src/components/whatsapp/` | WhatsAppChatList, WhatsAppConversation (→ `conversation/` package), WhatsAppQrModal, WhatsAppInfoDrawer |
| `src/hooks/` | useAuth, useRouter, useThemeCustomizer, useWorkspaceData, usePersistentState |
| `src/hooks/call/` | callConstants, callHelpers, useWebRTC, useEveVoice, useCallCenter |
| `src/lib/` | API clients — one per backend feature, all via `request.js` (`apiRequest`) |
| `src/pages/` | Route-level components (see Page Map below) |
| `src/pages/settings/` | Settings sections: Profile, AiModels, EveVoice, WhatsApp, Gmail, Github, etc. |
| `src/pages/workspace/` | WorkspacePage + IDE components (editor, browser, terminal, file tree) |
| `src/pages/landing/` | Cinematic landing (Framer Motion sections, scoped cinema.css) |
| `src/styles/` | tokens.css, base.css, components/, pages/, themes/ |
| `src/themes/` | Appearance engine (`themeApplicator`): White/Dark modes + geometry/motion options |
| `src/config/` | navigation.js, search/ package |
| `src/utils/` | Pure transformers (speech, calendar, projectLifecycle, fileSize) |
| `src-tauri/` | Tauri v2 desktop shell scaffold |

### Page Map

Routes are `/app/<page>` (router `hooks/useRouter.js`, page ids in `appPages.jsx`); detail routes carry an id segment.

| Route | Page | Notes |
|-------|------|-------|
| `/` | LandingPage | Public cinematic landing (`.cinema` pinned scope) |
| `/login` | AuthPage | Login / signup / forgot password |
| `/onboarding` | OnboardingPage | First-run setup |
| `/privacy`, `/terms` | Legal pages | Public |
| `/app/scheduler` | SchedulerPage | Default Home: Day/Week hourly timetable, AI Auto-Plan, Task Queue, Triage Inbox & Quick Drop |
| `/app/sources` | SourcesPage | Connected channels, ICS feeds, Notion/Slack/Discord & signed webhooks |
| `/app/dashboard` | DashboardPage | Editorial Bento layout via `dashboardConfig`, pulse summary, inline TodoWidget |
| `/app/projects`, `/app/projects/:id` | ProjectsPage → ProjectDetailPage | Lifecycle phases |
| `/app/jobs` | JobsPage | Application timeline chart |
| `/app/hackathons`, `/app/hackathons/:id` | HackathonsPage → HackathonDetailPage | Sources + manual entry |
| `/app/documents`, `/app/documents/:id` | DocumentsPage → DocumentOpenerPage | Monaco editor |
| `/app/todo` | TodoPage | Tasks with checkboxes |
| `/app/workspace` | WorkspacePage | Code IDE + Terminal + Browser |
| `/app/eve` (+ `/sessions`, `/memory`, `/call`, `/schedules`) | EvePage | Chat, sessions, memory, voice, schedules |
| `/app/compete` | CompetePage | Contests + coding stats (`stats`/`competitive-coding` resolve to its tabs) |
| `/app/calls` | CallsPage | WebRTC + Twilio PSTN |
| `/app/whatsapp` | WhatsAppPage | Chat list + conversation |
| `/app/mails` | MailsPage | Gmail OAuth inbox client + Calendar/Todo/Eve scheduling |
| `/app/chats` | ChatsPage | Team chats |
| `/app/contacts` | ContactsPage | → `contacts/` package |
| `/app/calendar` | CalendarPage | Google Calendar + ICS imports |
| `/app/usage` | UsagePage | AI usage summary + logs |
| `/app/setting` | SettingPage | → `settings/` sections |
| `/app/themes` | ThemesPage | White/Dark mode + geometry controls |
| `/app/profile` | ProfilePage | User profile |
| `/app/custom/:slug` | CustomPage | User-defined pages (`custom-<slug>` id) |

### API Clients (`src/lib/`)

One file per backend feature, all use `apiRequest()` from `request.js`:

| Client | Backend Feature |
|--------|----------------|
| `eveApi.js` | EVE chat, streaming, memories, voice, schedules |
| `schedulerApi.js` | AI timetable blocks, auto-plan, rebalance, intake triage & Quick Drop |
| `sourcesApi.js` | External scheduler source connectors & webhooks |
| `callsApi.js` | Calls (in-app + Twilio) |
| `callsSocket.js` | `/ws/calls` WebSocket |
| `whatsappApi.js` | WhatsApp CRUD |
| `whatsappSocket.js` | `/ws/whatsapp` WebSocket |
| `workspaceFilesApi.js` | Workspace file operations |
| `workspaceApi/` | Jobs, projects, hackathons, notifications, contests, calendar |
| `todosApi.js` | Todos |
| `documentsApi.js` | Documents |
| `contactsApi.js` | Contacts |
| `gmailApi.js` | Gmail OAuth inbox, send, modify, labels & scheduling |
| `googleCalendar.js` | Google Calendar |
| `googleContacts.js` | Google Contacts |
| `googleDriveApi.js` | Google Drive |
| `githubApi.js` | GitHub |
| `aiModelsApi.js` | AI provider/model settings |
| `eveSpeechApi.js` | STT/TTS provider settings |

---

## Backend (`server/`)

**Stack**: FastAPI (Python 3.12), SQLAlchemy 2.0 (async), Supabase/PostgreSQL 16, Redis

### Directory Structure

```text
server/app/
├── api/
│   ├── router.py              Central route registry
│   └── routes/                HTTP endpoints
│       ├── auth/              oauth, credentials, password, account, combine
│       ├── workspace/         jobs, hackathons, projects, notifications, contests, calendar
│       ├── whatsapp/          status, chats, messages, settings, webhook + _shared
│       ├── eve.py             Non-streaming chat
│       ├── eve_stream.py      SSE streaming chat
│       ├── calls.py           WebRTC in-app
│       ├── calls_twilio.py    PSTN via Twilio
│       ├── calls_ws.py        /ws/calls WebSocket
│       ├── whatsapp_ws.py     /ws/whatsapp WebSocket
│       ├── workspace_files.py File CRUD + sync
│       ├── ai_models.py       Provider/model settings
│       ├── eve_speech.py      STT/TTS settings
│       └── cron.py            Vercel cron endpoint
├── core/                      Shared infrastructure
│   ├── config.py              Settings dataclass (env vars)
│   ├── auth.py                Token creation/validation
│   ├── errors.py              HTTP error helpers
│   ├── http.py                httpx client factories
│   ├── dependencies.py        DI aliases (CurrentUser, DbClient)
│   ├── pagination.py          Cursor-based pagination
│   ├── cache.py               Redis/LRU abstraction
│   ├── worker.py              Background daemon
│   ├── rls.py                 Row-level security
│   └── ws/                    WebSocket base + facades
├── db/
│   ├── session.py             Engine, session, init_db
│   └── sql/                   Entity handlers + registry + base CRUD
├── models/                    SQLAlchemy models + mixins
├── repositories/              Data access (one per entity)
├── schemas/                   Pydantic request/response
├── services/                  Business logic
│   ├── eve/                   AI assistant (chat, stream, tools, handlers, memories)
│   ├── ai_models/             Multi-provider AI engine
│   ├── speech/                STT/TTS providers
│   ├── twilio/                PSTN integration
│   ├── whatsapp/              WhatsApp session + messaging
│   ├── oauth/                 OAuth helpers (google, github)
│   ├── web_browsing/          DuckDuckGo + page extraction
│   └── embeddings.py          OpenAI text-embedding-3-small
└── tests/                     pytest suite (unit/api/services/e2e)
```

### Layered Architecture

```
Routes → Services OR Repositories (not both for same op)
Services → Repositories, Core
Repositories → Core, Models
Core → nothing (foundation)
```

### Key Route Groups

| Group | Module | Key Endpoints |
|-------|--------|---------------|
| Auth | `routes/auth/` | `/auth/signup`, `/auth/login`, `/auth/google/*`, `/auth/merge-accounts` |
| EVE | `routes/eve.py` + `eve_stream.py` | `POST /eve/chat`, `POST /eve/chat/stream` (SSE) |
| Calls | `routes/calls.py` + `calls_twilio.py` | `/calls/incoming`, `/calls/trigger-eve`, `/calls/twilio`, `/calls/twilio/gather` |
| WhatsApp | `routes/whatsapp/` | `/whatsapp/status`, `/whatsapp/chats`, `/whatsapp/send`, `/whatsapp/webhook` |
| Workspace Files | `routes/workspace_files.py` | `/workspace-files/workspaces`, `/workspace-files/tree`, `/workspace-files/sync` |
| Settings | `routes/ai_models.py` + `eve_speech.py` | `/settings/ai-models`, `/settings/eve-speech` |

### Key Repositories

| Repository | Entity |
|------------|--------|
| `users.py` | User accounts |
| `projects.py` | Projects (with lifecycle phases) |
| `jobs.py` | Job applications |
| `todos.py` | Tasks |
| `documents.py` | Documents |
| `contacts.py` | Address book |
| `calls.py` | Call records |
| `eve.py` + `eve_sessions.py` | EVE memories + chat sessions |
| `workspace_files.py` | Workspace file metadata |
| `whatsapp.py` | WhatsApp messages/chats |

### Key Services

| Service | Purpose |
|---------|---------|
| `eve/` | AI chat orchestrator, streaming, tool dispatch, memory RAG, auto-remember |
| `ai_models/` | Multi-provider engine (OpenAI, Anthropic, Gemini, Ollama, OpenRouter, OpenCode) |
| `speech/` | STT (Groq Whisper) + TTS (Google Cloud, OpenRouter Fish) |
| `twilio/` | PSTN call initiation + TwiML |
| `whatsapp/` | Session pairing, message dispatch, Eve auto-reply |
| `web_browsing/` | DuckDuckGo search + page extraction |
| `embeddings.py` | OpenAI text-embedding-3-small (1536-dim) for memory RAG |

---

## Database (`sql/`)

| File | Purpose |
|------|---------|
| `extensions.sql` | pgvector extension |
| `schema.sql` | 18 CREATE TABLE statements (incl. `user_sessions`, `ai_usage`) |
| `migrations.sql` | Idempotent ALTER TABLE backfills |
| `indexes.sql` | Performance composites + HNSW vector index |

Key tables: `users`, `projects`, `jobs`, `todos`, `documents`, `contacts`, `calls`, `eve_memories`, `eve_sessions`, `whatsapp_chats`, `whatsapp_messages`, `workspace_files`, `notifications`, `hackathons`, `profiles`, `user_sessions`, `ai_usage` (+ `user_settings`/`workspace_files` etc.)

---

## Services (`services/`)

| Service | Purpose |
|---------|---------|
| `whatsapp-worker/` | Go WhatsMeow bridge — multi-device pairing, chat/message sync, webhooks |

---

## Infrastructure

| Component | Details |
|-----------|---------|
| `docker-compose.yml` | pgvector (128M), Redis (96M), server (512M), workspace-data, whatsapp-data |
| `nginx/` | Reverse proxy: 10r/s burst 60, Gzip, 20MB cap, security headers |
| `website/Dockerfile` | Multi-stage Node.js build + Nginx SPA |
| `server/Dockerfile` | Python 3.12-slim + Uvicorn |
| `vercel.json` | SPA rewrites `((?!api/).*)` + cron `*/15 * * * *` → `/api/v1/cron/execute-schedules` |

---

## Auth Architecture

- Bearer `itsdangerous` tokens (via `core/auth.py`)
- Google OAuth via `services/oauth/google.py`
- DI aliases: `CurrentUser`, `CurrentUserId`, `DbClient` (via `core/dependencies.py`)
- RLS: `SET LOCAL app.current_user_id` via `core/rls.py`

---

## Development Commands

```text
# Frontend (from website/)
npm run lint        # Oxlint
npm run build       # Production build
npm test            # Vitest

# Backend (from server/)
python -m pytest tests -q   # unit + api + services + e2e

# Smart test cache (from root) — skips unchanged suites and, with -PerFile,
# reruns only the test files that can reach your edit (ADR 0066).
./scripts/test-smart.ps1 -Scope server -PerFile
./scripts/test-smart.ps1 -Scope all -Force

# Docker (from root)
docker compose up --build -d
curl -i http://localhost/health
```

---

## Docs & ADRs (`docs/`)

| Path | Purpose |
|------|---------|
| `docs/BUILD.md` | Android APK/AAB, desktop MSI/NSIS, and OTA bundle builds |
| `docs/DEPLOY.md` | Docker stack, GCP VM, Vercel, TLS, and deploy troubleshooting |
| `docs/SPEECH_PROVIDERS.md` | STT/TTS provider comparison behind EVE voice |
| `docs/adr/README.md` | ADR index + rules (numbering, lifecycle, commit gate) |
| `docs/adr/_template.md` | ADR template (Status, Context, Decision, Consequences, Alternatives) |
| `docs/adr/0001`–`0084` | Decision records. Canonicals: 0043–0046; monochrome: 0057; opaque/UI audit: 0083–0084 |

ADRs: `docs/adr/NNNN-kebab-case-title.md` (zero-padded, sequential). Create via `_template.md`; commit with code; update `context.md` `Last updated`.

## Canonicals (do not re-create — reuse; see `ARCHITECTURE.md` §5)

```text
repositories/* = sole data API (db/sql internal) · core/errors.py = errors
core/pagination.py = pagination · core/config.py Settings + request.js API_URL = config
request.js apiRequest/fetchWithTimeout/getWsBase = transport · lib/storageKeys.js = keys
services/ai_models/config.extract_user_keys = AI keys · tokens.css vars = colors
services/prompts.py = prompts (backend-only; zero prompt content in website/src)
```

## Agent Rules (`AGENTS.md` §1)

- **No sub-agents** (§1.6): Direct execution only — never delegate via `Task`/sub-agents. Use `Grep` (with `include`) + `Read` on 1–2 files from `PROJECT_MAP.md`, `Bash`/`Edit`/`Write` directly; `TodoWrite` for large work.
- **Tiered loading** (§1.5): Tier 0 `AGENTS.md`+`PROJECT_MAP.md` (preloaded) → Tier 1 `PROJECT_MAP.md` → Tier 2 `context.md` (conditional) → Tier 3 targeted `Grep`/`Read`. No `Glob **/*` scans.
- **context.md** (§1.1): Living snapshot <15k, updated in same commit as code (single `Last updated` one-liner; old detail → `CHANGELOG.md`).
- **ADRs required** (§1.7): Non-trivial architecture → ADR in `docs/adr/` with lifecycle `Proposed→Accepted→Superseded`.
- **Single source of truth** (§1.10): Search first via `Grep`; reuse canonicals above; never duplicate business logic or state.

## Files to Ignore

```text
.git/  node_modules/  dist/  build/  .next/  coverage/  .cache/  vendor/
server/.env  server/.env.prod  website/.env
__pycache__/  *.pyc  .DS_Store
server/tests/support/  # Test scaffolding only
```
