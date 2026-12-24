# AGENTS.md

Permanent rules and architecture boundaries for AI agents working in **Stride**.
Use `context.md` for the current state and file index, and `docs/OPERATIONS.md` for build, deploy, and security details.

---

## 1. Core Workflow

- **Read selectively**: Use `context.md` to locate 1–2 target files, then targeted `Grep` (with file filters) and `Read`. Never brute-scan the whole tree.
- **Direct execution**: Do not delegate work to sub-agents unless the user explicitly asks for them.
- **Keep `context.md` current**: When changing routes, pages, services, repositories, schema, env vars, or architecture, update `context.md` (with a one-line `Last updated` header) in the same commit. Keep it under 15k chars.
- **Maintain `todo.md`**: Track planned feature additions in `todo.md` and remove an item once it is implemented.
- **Ask when unsure**: Clarify ambiguous requirements or schema/design decisions instead of guessing.
- **Never delete secrets**: Never delete, clear, or commit `.env` files, API keys, credentials, or service account JSON files.
- **No mock/demo UI data**: Production pages and components must use real API data or explicit `LoadingState`/`EmptyState`. Keep fixtures/mocks in `tests/` or `*.mock.*` / `*.fixture.*`.
- **Fix root causes**: No temp fixes, `setTimeout` race hacks, empty `catch {}`, unjustified suppressions, `!important` overrides, or skipped/commented-out tests.
- **Reuse before creating**: Search the codebase first. Never duplicate an existing canonical module, hook, primitive, or service.

---

## 2. Code Structure & Hygiene

- **One file = one feature, one function = one thing**: Split multi-responsibility files into feature packages with thin `__init__.py` / `index.js` facades preserving the original import path.
- **File size limit**: Keep files under ~400 lines (hard limit 500).
- **Clean code**: DRY, KISS, YAGNI, guard clauses over deep nesting, named constants over magic values, explicit error handling, no dead code or unused imports.
- **Naming**:
  - Frontend: `PascalCase.jsx` components, `use*.js` hooks, `<feature>Api.js` / `<feature>Socket.js` clients, `kebab-case.css` & `.kebab-case` classes, `--kebab-case` CSS tokens.
  - Backend: `snake_case.py` modules/functions/DB columns, `PascalCase` classes, `UPPER_SNAKE_CASE` constants/env vars, `kebab-case` URL paths.
- **Imports & dependencies**: Relative imports in `website/src` (no `@/` aliases); absolute `app.*` imports in `server/app`. Ask before adding new npm/pip packages or frameworks.

---

## 3. System Architecture & Canonical Modules

```text
Browser / Tauri / Capacitor (website/src) ── HTTPS & WS ──► FastAPI (server/app)
  Routes (thin HTTP) → Services (business logic) → Repositories (data access) → Core / Models / db/sql → PostgreSQL 16 + pgvector
Go WhatsMeow worker (services/whatsapp-worker) ── HMAC webhook ──► /api/v1/whatsapp/*
ServerBackgroundWorker (Docker) | Vercel Cron /api/v1/cron/* (serverless)
```

- **Truth**: PostgreSQL is authoritative. Redis/LRU and `localStorage` caches are optimizations only, never truth.
- **Single Source of Truth — reuse these canonicals**:

| Concept | Canonical | Rule |
|---|---|---|
| Data access (BE) | `server/app/repositories/*` | Sole public data API; routes/services never import `app.db.sql` directly |
| Errors (BE) | `server/app/core/errors.py` | Use `not_found`, `bad_request`, `unauthorized`, `forbidden`, `conflict`, `unprocessable`, `service_unavailable`, `bad_gateway`, `internal` (raw `HTTPException` only for documented upstream passthrough) |
| User-owned rows (BE) | `server/app/repositories/user_rows.py` (`UserRows`) + a `Table` in `db/sql/` | Ownership, soft delete, paging and RLS; settings via `repositories/settings.py`, linked accounts via `repositories/integration_accounts.py` |
| Pagination (BE) | `server/app/core/pagination.py` | Keyset cursor `(created_at, id)` + `limit+1` + `PageResponse` |
| Auth & DI (BE) | `server/app/core/auth.py`, `core/dependencies.py`, `core/rls.py` | Always use `CurrentUser`, `CurrentUserId`, `DbClient`; RLS via `SET LOCAL app.current_user_id` |
| Config (BE) | `server/app/core/config.py` (`Settings`) | Single env/config source (including `is_serverless`, `updates_dir`) |
| HTTP client (BE) | `server/app/core/http.py` | Use `create_async_client` / `create_sync_client` |
| Prompts (BE) | `server/app/services/prompts.py` | Backend-only; zero prompt content in `website/src` |
| AI user keys (BE) | `server/app/services/ai_models/config.py` (`extract_user_keys`) | `/settings/ai-models` = preference CRUD; `/models` = live discovery |
| API transport (FE) | `website/src/lib/request.js` (`apiRequest`, `fetchWithTimeout`, `API_URL`, `getWsBase`) | Raw `fetch` only for OAuth popups, binary/MediaSource, or SSE with inline comment |
| Storage keys (FE) | `website/src/lib/storageKeys.js` + `usePersistentState` | Never redefine key strings |
| Design tokens (FE) | `website/src/styles/tokens.css` + `styles/themes/{index,dark,void}.css` | Colors via `var(--…)` only |

---

## 4. Frontend Rules (`website/`)

- **Stack**: React 19 (functional components + hooks), Vite, vanilla CSS with design tokens, Monaco Editor, `lucide-react` icons only.
- **Reuse UI primitives** in `src/components/ui/` (`PageTemplate`, `Modal`, `MailModal`, `ConfirmDialog`, `PageHeader`, `EmptyState`, `FormField`, `CustomDropdown`, `CalendarPicker`, `TabNav`, `SectionHeading`, `SettingsCard`, `MetricCard`, `SearchBar`, `Pagination`, `FilterBar`, `Alert`, `LoadingState`, `Avatar`, `Badge`, `Markdown`). Topbar owns the page title; `PageHeader` is toolbar-only.
- **Page layout**: Every `/app` page renders through `PageTemplate` (`flow` or `fill` variant) and passes content via its slots. Its `tabs` slot shows in the topbar; use `TabNav` with icons and no size overrides. Never add page-root layout rules or outer margins in page CSS; spacing comes from `--page-gap` and the page margin from `--page-edge`; pages use the full width (no max-width cap).
- **Design system & CSS**:
  - Preserve `src/App.css` import order: `tokens.css → base.css → utilities.css → responsive.css → components/*.css → pages/*.css → layout-symmetry.css`.
  - One CSS file per component/page, prefixed `kebab-case` classes, no inline `style={{ ... }}` except dynamic CSS custom properties (e.g. `--progress`).
  - **Tokens only**: No bare hex/`rgb()`/`hsl()` literals outside `styles/themes/`, pinned scoped defaults, `var(--x, fallback)`, or neutral elevation shadows. Use `color-mix(in srgb, var(--…) N%, transparent)` for tints.
  - **Section colors**: Each sidebar item owns one unique `--module-*` color; `useSectionColor` applies it to the open page as `--color-primary` (`styles/themes/sections.css`). Use `--color-primary` for highlights and actions; icons, cards and other decoration stay neutral, except tiles that stand for another section (dashboard widgets, the Eve card on Calls), which wear that section's color. `--accent-*` only where color carries meaning (status, timetable block types, charts).
  - **Modes**: Support Loopsii Paper (light default), Drafting Dark (`html.dark-theme`), and Void Obsidian IDE (`html.void-theme`). Zero violet/lavender hues.
  - **No glassmorphism & no neon glow**: No `--glass-*`, no `backdrop-filter: blur()`, no `--glow-*`, no accent-tinted outer shadows or halos. Use solid surfaces, borders, and `--shadow-*` tokens. Use standard button classes (`.primary-button`, `.secondary-button`, `.danger-button`, `.icon-button`).
- **Layout & Accessibility**:
  - Full-height, non-clipped layouts across desktop, tablet, and mobile (down to 320px); no unintended horizontal scrollbars.
  - Semantic HTML (`button`, `nav`, `main`, `header`), accessible names on icon-only buttons, visible `:focus-visible`, labeled form controls, and `prefers-reduced-motion` support.
- **State & API**: No global state library (use React hooks/context + `usePersistentState`). One named-export API client per backend feature in `src/lib/`.

---

## 5. Backend Rules (`server/`)

- **Stack**: FastAPI (Python 3.12), Async SQLAlchemy 2.0, PostgreSQL 16 + pgvector, Redis/LRU cache, stdlib `logging` (no `loguru`).
- **Strict 4-layer boundaries**:
  - `api/routes/`: Thin controllers (parse → validate → delegate → respond). No business logic or SQL.
  - `services/`: Business logic, orchestration, AI, external APIs. Never import FastAPI types (`Request`, `Response`, `HTTPException`).
  - `repositories/`: Pure CRUD/queries/pagination/soft-delete (one per entity). No business logic or HTTP calls.
  - `schemas/` & `models/`: Pydantic request/response models; SQLAlchemy models using `TimestampMixin`, `SoftDeleteMixin`, `UserOwnedMixin`.
- **Migrations**: Automatic on server start (`app/db/migrations/`). New tables, columns and non-unique indexes come from the models; required columns need a `default`. Data changes, renames, type changes and unique indexes need a new entry at the end of `migrations/steps.py` — never edit a shipped one.
- **SQL**: Mirror schema changes in `sql/` for manual setup, keeping `extensions.sql`, `schema.sql`, `migrations.sql`, `indexes.sql` idempotent (`IF NOT EXISTS`). Use soft-delete (`WHERE deleted=false`) and composite indexes.
- **API conventions**: `/api/v1` prefix, REST verbs, `{ "detail": "…" }` errors, SSE with `text/event-stream` + `X-Accel-Buffering: no`.
- **Background & Serverless**: Docker uses `ServerBackgroundWorker` (`core/worker.py`); Vercel uses Cron endpoints (`/api/v1/cron/*`) verified with `CRON_SECRET`. Check `is_serverless` to avoid duplicating work.

---

## 6. Verification & Git

Run relevant checks before finishing:
- **Frontend (`website/`)**: `npm run lint`, `npm run build`, `npm test`
- **Backend (`server/`)**: `.\.venv\Scripts\python.exe -m pytest tests -q` (or `./scripts/test-smart.ps1 -Scope all`)

Git hygiene:
- Commit all intended changes (including `context.md` updates) with a concise imperative commit message; never commit `.env`, secrets, or build artifacts.
- Push to the current branch's upstream on completion (never force-push); report any push error directly.
