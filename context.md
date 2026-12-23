# Stride Context

Living snapshot for AI agents. `AGENTS.md` holds permanent rules; this file holds the **current state**. See `CHANGELOG.md` for history and `PROJECT_MAP.md` for the file index.
Last updated: 2026-12-23 — Loopsii tactile editorial redesign: light-first Loopsii Paper + Drafting Dark + preserved Void IDE, zero-violet chromatic tokens, floating shell, landing-scoped Lenis+GSAP, flagship app polish (ADR 0088).

## Contents
1. [Overview](#1-overview) · 2. [Repository structure](#2-repository-structure) · 3. [Backend](#3-backend) · 4. [Frontend](#4-frontend) · 5. [Design system](#5-design-system) · 6. [Current snapshot](#6-current-snapshot) · 7. [Limitations](#7-limitations) · 8. [Verification](#8-verification)

## 1. Overview
AI timetable & task scheduler uniting all user sources (Gmail, WhatsApp, Google Calendar & ICS feeds, Google Chat, Call transcripts, Quick Drop text/PDF/image/ICS, Notion/Slack/Discord/Webhooks) with Stride's integrated workspace modules (projects, jobs, tasks, documents, code IDE, hackathons, competitive programming, and EVE AI assistant).

- **Frontend** (`/website`): React 19 + Vite + Vanilla CSS (Loopsii tactile editorial semantic tokens; Light-first Paper Grid, Drafting Dark, and preserved Void Obsidian IDE, ADR 0088) + Monaco Editor. Docker multi-stage + Nginx. `vite define __APP_VERSION__` + updaters (`updatesApi`, `desktopUpdater`, `androidUpdater`, `otaUpdater`, `useAutoUpdater`, `UpdateBanner`, `UpdateSection` in Settings).
- **Backend** (`/server`): FastAPI + Supabase PostgreSQL 16 + pgvector + Async SQLAlchemy 2.0. Mount `server/static/updates` at `/updates` (StaticFiles) + `/api/v1/updates` (check/latest/android/ota).
- **Desktop** (`/website/src-tauri`): Tauri v2 + bundle `msi/nsis` + `tauri-plugin-updater/process` (pubkey in tauri.conf, endpoints `api.stride.../updates/latest.json`).
- **Worker** (`/services/whatsapp-worker`): Go (WhatsMeow) bridge.
- **Build** (`/scripts`): `build-{android,desktop,ota,all}.{ps1,sh}` + `lib/common.ps1` (signing via `TAURI_SIGNING_PRIVATE_KEY`/`ANDROID_KEYSTORE_*`, version sync, `cap sync`, `gradlew`/`tauri build`, scp publish) — see `docs/BUILD.md`.
- **Auth:** Bearer `itsdangerous` tokens + Google OAuth (web popup + native deep-link `com.stride.app://` / `app.stride.workspace://` via `platform` state → 302, Capacitor Browser/App + Tauri deep-link, `isNativeApp` landing→login, 16px mobile inputs). Deploy targets Vercel (serverless) or Docker VM.

## 2. Repository structure
See `PROJECT_MAP.md` for route and directory maps. Code lives in `website/`, `server/`, and `services/whatsapp-worker/`. SQL is under `sql/`, deployment in `nginx/` and `scripts/`, and decisions in `docs/adr/`.

## 3. Backend
- **Factory:** `server/app/main.py` `create_app()` — lifespan (CORS, `/api/v1` router, `/ws/calls`, `/ws/whatsapp`, `ServerBackgroundWorker`).
- **Worker:** `core/worker.py` `ServerBackgroundWorker` (Docker) + Vercel Cron `vercel.json` → `/api/v1/cron/execute-schedules` `*/15 * * * *` (serverless, rewrites `((?!api/).*)`). Verify `CRON_SECRET`.
- **Prefix:** `/api/v1`. Auth via `core/auth.py`. Errors via `core/errors.py`. Pagination via `core/pagination.py` (cursor `created_at,id` + `limit+1`).
- **Layering:** Routes → Services/Repos → Core/Models. Never import FastAPI types in Services/Repos. Use `CurrentUser`/`CurrentUserId`/`DbClient` from `core/dependencies.py`.
- **Route groups and services:** See `PROJECT_MAP.md` for domain packages. Collections use repositories with shared soft-delete, snapshot, and pagination helpers. AI provider errors use `AIServiceError` and `classify_provider_error`; provider caps and fallbacks are documented in ADRs 0007 and 0014. Eve UI preferences sanitize CSS and keep 20 revisions.
 - **DB:** `models/` (`UserSession` for devices) + mixins. SQL in `sql/` (idempotent, `user_sessions` + `ix_user_sessions_*`). `db/sql/` handlers + `registry.py` dispatch + `base.py` CRUD + RLS `SET LOCAL app.current_user_id`. Device sessions 30d expiry, 10 cap LRU.
 - **Performance:** hot reads `async+to_thread`, composite indexes, pools `5/5 recycle 300`, Redis/LRU `cached` + SWR snapshots in `core/cache.py` — **SWR for stale only; a cold miss blocks on the loader** (no false empty list; loader failures log/surface, `snapshot_read_http` keeps loader `HTTPException` — ADR 0062). Provider-backed GitHub/Calendar/Drive/Gmail/coding-stats/contests/hackathons/dashboard reads serve snapshots while refreshing. `usage:summary/logs` `SHORT 30s` + invalidates. Rate-limit `10r/s burst 60` + CORS `$cors_allow_*` + `RateLimitMiddleware`.
- **Logging and health:** ADR 0050 documents Docker file rotation and serverless stdout. `/health` checks database, cache, WhatsApp, and workspace with bounded probes. `/health/ready` serves zero-I/O liveness (ADR 0063).
- **Dashboard performance:** GitHub `/data` accepts `repository_limit`/`include_stats`; the dashboard caches 60s and requests the 3 newest repositories without contribution history, while Projects/Stats request full data.

## 4. Frontend
- **Entry:** `website/src/main.jsx` → `App.jsx` (routing + workspace state). **Layout:** `layouts/AppLayout.jsx`.
 - **UI primitives** `components/ui/` (`Modal`, `MailModal`, `ConfirmDialog`, `EmptyState`, `CustomDropdown`, `CalendarPicker`, `Markdown`, `TabNav`, `SectionHeading`, `SettingsCard`, `MetricCard`, `SearchBar`, `Pagination`, `FilterBar`, `Alert`, `LoadingState`, `Avatar`, `Badge`, `EveUiBanner`) — reuse before creating ad-hoc. Page titles live in the topbar; actions in `.page-inline-actions`. **Eve Avatar** `components/eve/avatar/` (`EveAvatar`, `EveGlobalCompanion`, `EveInlineAvatar`, `VrmModel`/`Live2DModel`, hooks `useEveAvatarState`/`useLipSync`/`useEyeTracking`/`useAvatarPref`/`useAvatarLifecycle`, `EveAvatarProvider` + `EveGlobalCompanionHost`, `useEveAvatar` in its own module) — glass `eve-avatar.css`.
- **Hooks:** `hooks/` (`useAuth`, `useRouter`, `useThemeCustomizer`, `useWorkspaceData` staggered, `useCustomUI`, `useDevices`, `useSyncEvents`, `call/` `useWebRTC`/`useEveVoice`/`useCallCenter`) + `usePersistentState`.
  - **Sidebar (ADR 0065 / 0088):** `components/Sidebar.jsx` — floating `12px`-inset rounded dock (`border-radius: 20px`) in Paper/Dark modes and full-height IDE rail in Void (`void-shell.css`); collapsed icon rail (`--sidebar-collapsed` 72px) expands on hover (`--sidebar-expanded` 244px) via `sidebarHoverIntent.js` (90ms open / 260ms collapse); `stride.sidebar-expanded` stores only the pin; ≤900px stays a drawer + 4-column floating `MobileTabBar`.
  - **Header (`Header.jsx`):** floating capsule `.topbar` with explicit Light ↔ Dark mode toggle (`CUSTOM_THEME_KEY` + `stride:theme-change`), `⌘K` search modal, notifications, and profile menu.
  - **API clients** `lib/` — one per backend feature via `request.js` `apiRequest` (dedup + cache 30s/15s + concurrency 6 + retries + `X-Device-Id`, 401 logout). `authApi` device-aware, `uiPreferencesApi`, `eveAvatarApi`, `firebase.js`.
  - **Brand:** `components/StrideLogo.jsx` — brushstroke "S" masked in `currentColor` via `--stride-mark-tv` (`styles/components/brand-mark.css`) over `public/logo-mark.png`; app/PWA/touch icons are white tiles (`public/logo.png`, `public/icons/*`, `favicon.ico`) built from `website/assets/icon.png` (ADR 0061).
  - **Pages:** Dashboard, Projects, Jobs, Hackathons, Todo, Documents, Workspace (IDE + Eve + Browser), Eve (chat+memory+voice+schedules), Compete (contests + coding stats), Calls, WhatsApp, Mails, Calendar, Contacts, `UsagePage`, Settings, `CustomPage`, Themes, Profile, Onboarding, Landing, Avatar overlay window (`/app/avatar-overlay`). Full route map: `PROJECT_MAP.md`. Global `EveGlobalCompanion` dock.
     - **Config:** `config/navigation.js`, `config/search/` (7 modules), `dashboard/dashboardConfig.js`, `themes/` (`themeApplicator` engine + `THEME_MODES`, ADR 0088), `utils/` pure transformers, `styles/` import chain + `eve-avatar.css` (Vite `avatar-3d`/`avatar-live2d` chunks), `public/avatars/` examples.

## 5. Design system
- **Palette (ADR 0088, supersedes 0057/0087):** light-first **Loopsii Paper** (`#F4F7FB` canvas + `28px` `#E2E8F0` grid, `#FFFFFF` cards, `#111418` ink), **Drafting Dark** (`#0F131A` canvas, `#1E2633` grid, `#161C26` cards, `#F8FAFC` ink), and preserved **Void Obsidian IDE** (`html.void-theme` in `void.css`/`void-shell.css`). Zero violet/lavender anywhere; legacy `--color-purple`/`--badge-purple` names map to terracotta/cobalt.
- **Accents & type:** `--accent-{orange,blue,lime,sage}` + chromatic `--module-*`. Fonts: `Plus Jakarta Sans` (default), `Instrument Serif`, `Caveat`, `JetBrains Mono`. `--canvas-grid-bg` is scoped away from `body`, `.avatar-overlay-root`, and `void-theme`.
- **Engine:** `themes/themeApplicator.js` (`THEME_MODES`, `DEFAULT_APPEARANCE` `jakarta`/`rounded`/`default`/`subtle`/`normal`, `resolveMode`/`readStoredMode` defaulting `'light'`, `applyTheme()`). `useThemeCustomizer` persists `stride.custom_theme`; `ThemesPage` renders swatches, geometry, preview, JSON export/import.
- **Tokens & motion:** `styles/tokens.css` (8pt `--space-*`, `--content-max-width` 1440, `--header-height` 64/58, `--shadow-{card,pill,float,lifted}`); `layout-symmetry.css` modes via `AppLayout.jsx` (ADR 0084); `App.css` import chain. `lenis` + `gsap` (`ScrollTrigger`) scope strictly to `pages/landing/` (`useLoopsiiScroll.js`, disabled on `prefers-reduced-motion`, cleaned up on unmount).
- **CSS & icons:** one sheet per component/page (`<=400`L), semantic vars (no monochrome `dark-theme` overrides). Icons `lucide-react` (full-color brand SVGs permitted on Landing/Sources).

## 6. Current snapshot
- **Eve latency/streaming (ADRs 0041/0014):** memory extraction runs after `done` on a daemon thread; 30s RAG cache, `MAX_INJECTED_MEMORIES=15`, 5-min session cache, `asyncio.Queue` SSE bridge. `openai_compat` caps `max_tokens` per provider, retries quota halved, then `_FALLBACK_ORDER`.
- **Eve Avatar (ADR 0012):** dual VRM+Live2D via `EveAvatarProvider` (lip-sync + `BroadcastChannel`); global companion, inline micro, desktop overlay, `EveAvatarSection`; `/eve/avatar/*` validates into `avatars/{uid}/`.
- **EVE/voice:** multi-provider + live `/v1/models`; SSE `delta`/`thinking`/`tool`/`done` + RAG + auto-remember (capped 3); tools: workspace files, web, WhatsApp, browser, schedule, UI; `ModelSelectorDropdown` + `openrouter/free` default; `voice_fast.py` Groq 8b-instant + `POST /eve/voice/stream` + Twilio `ConversationRelay`; STT browser/Groq/Deepgram, TTS Google/OpenRouter Fish.
- **Eve voice settings:** `pages/settings/EveVoiceSection.jsx` composes `EveSpeechProviderCard` + `useEveSpeechProviders` (catalog load, saved-preference restore).
- **Calls/search:** `in_app` WebRTC vs Twilio PSTN + `CallWSManager` + `BroadcastChannel`; `⌘K` palette + Landing (`loopsii-{base,hero,sections,motion}.css`, `useLoopsiiScroll.js`, ADR 0088).
- **WhatsApp:** `pages/WhatsAppPage.jsx` + `pages/whatsapp/useWhatsAppSocket.js` (socket event dispatch; `normalizeChatId` in `components/whatsapp/conversation/utils.js` is the canonical JID normalizer). **Eve reply gate (ADR 0064):** `services/whatsapp_trigger.py` `should_eve_reply` is the single authority — a real chat is answered only on a bounded `@eve` token (keywords/owner aliases/bare `eve` no longer authorize); the in-app `eve` chat answers incoming only; Eve never replies to her own messages. Called from `routes/whatsapp/webhook.py`, `services/whatsapp.py:send_message`, and `services/eve/handlers/whatsapp.py` (`should_deliver_to_whatsapp` gates the agent send tool). Settings → WhatsApp shows a read-only trigger rule; `keywords` is deprecated in the schema.
- **Workspace UX (ADR 0085):** First-load skeletons, retry controls, stale records during refresh failures, and request error categories. Active workspace, Scheduler, Gmail, and Chat reads refresh on reconnect. Soft-deleted records offer Undo. Gmail undo uses account-scoped untrash or label changes.
- **Dashboard and Settings:** Keyboard ordering, sections, widths, and presets use dashboard preference v4. Settings groups Profile, Integrations, Sources, Appearance, and Account while retaining legacy anchors.
- **First run:** New accounts can add a task before opening Scheduler, with a dismissible guide. Initial English catalogs cover onboarding, Scheduler, Settings, and feedback. Dev `?locale=en-XA` expands those strings. See `website/UX_AUDIT.md` and the pending review in `docs/UX-11-data-handling-review.md`.
- **Branding:** Stride everywhere — storage/event keys, Docker/DB/image names, log files, native IDs, domains (ADR 0056).

## 7. Limitations
- Avatar Studio was removed (ADR 0059); previously saved modeling projects remain on disk, unreachable. Eve Avatar is unaffected.
- Calendar create/edit not implemented. Mail attachments/forwarding/rich-text/drafts not implemented. Calls use STUN only — TURN needed for strict NAT. Frontend bundle emits size advisory.
- Cold snapshot reads block on the loader (ADR 0062) — first read per key pays provider latency.
- The rebrand (ADR 0056) is not deploy-ready alone: DNS + TLS for `stride.susindran.in`/`api.stride.susindran.in`, Google/GitHub OAuth redirect re-registration, the Vercel Primary domain, and the `com.stride.app`/`app.stride.workspace` deep-link schemes must be provisioned before the next release.

## 8. Verification
```text
# Frontend (website/)
npm run lint && npm run build && npm test
# Backend (server/) — use the venv interpreter
.\.venv\Scripts\python.exe -m pytest tests -q          # xdist parallel, 30s timeout, per-worker SQLite
.\.venv\Scripts\python.exe -m pytest tests -n 0 -o addopts="" --tb=line -q   # serial, readable summary
# Smart cache — skips scopes whose content hash is unchanged (fail-closed)
./scripts/test-smart.ps1 -Scope all  # server|website|worker, -Force to override
# Docker
docker compose config && curl -i http://localhost/health
```
Tests: pytest `asyncio_mode=auto` + `xdist loadfile` + `timeout 30`, harness `tests/support/` (per-worker SQLite, truncate rows, real tokens, scripted AI providers), `tests/{unit,api,services,e2e}` — Eve auto-memory disabled globally, WS ping 0.1s in tests.
