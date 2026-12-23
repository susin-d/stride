# Architecture Decision Records (ADRs)

> Living index of architectural decisions for **Stride**. See `AGENTS.md` §1.7 for the mandate and `_template.md` for the template.

## Rules

- Location: `docs/adr/NNNN-kebab-case-title.md` (zero-padded, sequential, never reuse numbers).
- Template: `_template.md` (Status, Context, Decision, Consequences, Alternatives).
- Commit: ADR must be in the **same commit** as the code it justifies.
- Lifecycle: `Proposed → Accepted → Superseded/Deprecated` — update `Status` in-place and cross-link replacement.

## Index

| ADR | Title | Status | Date |
|-----|-------|--------|------|
| [0001](0001-no-sub-agents-context-first-adr-required.md) | No sub-agents, context.md first, ADRs required | Accepted | 2026-08-30 |
| [0002](0002-fix-eve-tool-calling-adapter.md) | Fix Eve tool calling for OpenAI-compatible providers and add Groq | Accepted | 2026-08-30 |
| [0003](0003-build-scripts-android-tauri.md) | Build scripts for Android (Capacitor) + Desktop EXE (Tauri) | Accepted | 2026-08-31 |
| [0004](0004-backend-hosted-auto-update.md) | Backend-hosted auto-update (Tauri signed + APK sideload + OTA) | Accepted | 2026-08-31 |
| [0005](0005-ai-provider-hardening-universal-openai.md) | AI provider hardening: universal OpenAI default + adapter fixes | Accepted | 2026-08-31 |
| [0006](0006-canonical-domain-stride-susindran-in.md) | Canonical domain stride.susindran.in + api.stride.susindran.in | Accepted | 2026-08-31 |
| [0007](0007-differentiated-ai-error-messages.md) | Differentiated AI provider error messages (rate limit vs other) | Accepted | 2026-08-31 |
| [0008](0008-oauth-deep-link-mobile-auth.md) | OAuth deep-link for native + mobile login layout | Accepted | 2026-08-31 |
| [0009](0009-ui-ux-design-system-and-routing-hardening.md) | UI/UX design system and routing hardening (modal dedup, delete redirect, navigateWorkspace, LoadingState, CustomDropdown search, inline style cleanup) | Accepted | 2026-09-01 |
| [0010](0010-glassmorphism-design-system.md) | Glassmorphism design system — frosted-glass tokens, background mesh, 12 surface categories, reduced-motion support | Superseded by 0083 | 2026-09-01 |
| [0011](0011-spectrum-color-role-system.md) | Spectrum color role system — per-element unique hue assignment replacing monochrome rule; light/dark/stone preserved | Superseded by 0019 | 2026-09-01 |
| [0012](0012-eve-avatar-live2d-3d.md) | Eve Avatar — Live2D + 3D VRM dual renderer, global + inline, auto-theme, upload + examples | Accepted | 2026-09-01 |
| [0013](0013-default-openrouter-free-and-ui-strict-fix.md) | Default to OpenRouter Free Router and fix UI tool strict schema | Accepted | 2026-09-01 |
| [0014](0014-eve-provider-quota-fallback-and-streaming.md) | Eve provider quota fallback and streaming text animation | Accepted | 2026-09-01 |
| [0015](0015-lazy-public-shell-auth-storage-split.md) | Break request/authApi cycle (authStorage) and lazy-load public shell; index 248 → 152 kB | Accepted | 2026-09-04 |
| [0016](0016-modular-avatar-engine-chunks.md) | Modular avatar engine chunks (three-core/vrm-loader/pixi/live2d); all chunks < 600 kB, zero build warnings | Accepted | 2026-09-04 |
| [0017](0017-sub-100kb-shell-modals-keep-vendor-whole.md) | Sub-100 kB pass: defer shell modals (index 152→107 kB); vendor/icons stay whole with evidence | Accepted | 2026-09-04 |
| [0018](0018-optimize-all-lucide-pixi-themes.md) | Optimize all: lucide 1.40 (icons 469→43 kB), single-pixi override, theme leaf (index →113 kB), drop drei/fiber | Accepted | 2026-09-04 |
| [0019](0019-multi-color-redesign-and-module-theming.md) | Multi-color redesign, module accent theming, and monochrome retirement | Superseded by 0057 | 2026-09-06 |
| [0020](0020-landing-cinematic-module-theming.md) | Landing cinematic module theming — ADR 0019 accents + light variant, full section theming | Superseded by 0057 (palette; structure retained) | 2026-09-06 |
| [0021](0021-auth-cinematic-centered-card.md) | Auth cinematic centered card — shared AuthShell for login/signup/forgot-password | Superseded by 0025 | 2026-09-06 |
| [0022](0022-single-source-color-palette.md) | Single-source color palette in tokens.css — var() everywhere, dead legacy landing CSS removed | Accepted (amended by 0057 — monochrome palette) | 2026-09-06 |
| [0023](0023-crimson-noir-default-dark-theme.md) | Crimson Noir default dark theme + landing planet/mountain SVG scenery | Superseded by 0057 | 2026-09-06 |
| [0024](0024-landing-bold-experimental-redesign.md) | Landing bold experimental redesign — Code/Create/Evolve arc, rich cinematic motion, CSS split | Superseded by 0057 (palette; redesign retained) | 2026-09-06 |
| [0025](0025-auth-split-screen-brand-panel.md) | Auth split-screen — minimal brand panel + perspective grid floor, form right, all flows | Accepted | 2026-09-06 |
| [0026](0026-auth-pinned-landing-theme.md) | Auth pinned to landing Crimson Noir theme in both app themes | Superseded by 0057 (pinned to monochrome ramp) | 2026-09-06 |
| [0027](0027-app-ia-nav-regroup.md) | App IA regroup — Home/Code/Create/Evolve/Connect/You; Eve tabs, Compete, Studio tabs | Accepted | 2026-09-06 |
| [0028](0028-crimson-noir-default-and-motion.md) | Crimson Noir default for fresh visitors + CSS page-enter motion language | Superseded by 0057 (palette half) | 2026-09-06 |
| [0029](0029-shell-mobile-tabbar-ask-eve.md) | Shell: mobile bottom tab bar + sidebar Ask Eve + palette event bridge | Accepted | 2026-09-06 |
| [0030](0030-crimson-primary-light-theme.md) | Crimson primary in light theme — unify with dark/landing, keep Work/Chats indigo | Superseded by 0057 | 2026-09-06 |
| [0031](0031-home-sidebar-accent-follows-primary.md) | Home sidebar accent follows primary — Dashboard/HOME crimson, Code keeps Work indigo | Superseded by 0057 | 2026-09-06 |
| [0032](0032-eve-desktop-overlay-window.md) | Eve desktop overlay window — transparent Tauri secondary window floating above all apps | Accepted | 2026-09-06 |
| [0033](0033-avatar-studio-framing-and-pan-zoom.md) | Avatar Studio framing — in-canvas drag-pan, wheel-zoom, dblclick-reset, persisted `userPan`/`userZoom` | Removed by 0059 | 2026-09-06 |
| [0034](0034-avatar-modeling-studio-projects.md) | Avatar modeling studio workspace with versioned scenes and managed binary assets | Removed by 0059 | 2026-09-06 |
| [0035](0035-studio-product-area-redesign.md) | Unified Studio product-area redesign with real-data presentation metadata | Accepted | 2026-09-06 |
| [0036](0036-studio-project-uuid-identifiers.md) | UUID identifiers for Studio project routes and full-height detail shell | Accepted | 2026-09-06 |
| [0037](0037-per-turn-eve-model-selection.md) | Per-turn EVE model selection in the Workspace Agent composer | Accepted | 2026-09-07 |
| [0038](0038-studio-preview-embedding-policy.md) | Scoped cross-origin embedding policy for signed Studio previews | Accepted | 2026-09-07 |
| [0039](0039-avatar-studio-editor-state-and-capabilities.md) | Avatar Studio schema v2, normalized formats, animation state, and capability-aware tools | Removed by 0059 | 2026-09-07 |
| [0040](0040-avatar-studio-eve-editor-actions.md) | Validated Eve-to-Avatar-Studio action protocol with frontend confirmation | Removed by 0059 | 2026-09-07 |
| [0041](0041-ai-latency-reduction.md) | AI latency reduction & pre-LLM pipeline optimization (async auto-memory, RAG cache, SSE asyncio queue) | Accepted | 2026-09-09 |
| [0042](0042-whatsapp-chats-pagination-and-background-sync.md) | WhatsApp chats endpoint cursor-based pagination and non-blocking background sync | Accepted | 2026-09-10 |
| [0043](0043-single-data-access-layer.md) | Single data-access layer: repositories public, db/sql internal | Accepted | 2026-09-10 |
| [0044](0044-canonical-backend-errors.md) | Canonical backend errors via core/errors | Accepted | 2026-09-10 |
| [0045](0045-canonical-configuration.md) | Canonical configuration: Settings singleton + one API_URL + storage keys | Accepted | 2026-09-10 |
| [0046](0046-transport-and-ai-route-ownership.md) | Transport canonicals: apiRequest, shared WS base, updater roles, AI route ownership | Accepted | 2026-09-10 |
| [0047](0047-avatar-studio-zoom-fix.md) | Avatar Studio unified zoom state & smooth wheel zoom (renumbered from 0034) | Removed by 0059 | 2026-09-06 |
| [0048](0048-smart-test-cache-skip-on-no-change.md) | Smart test cache: skip suites when content is unchanged | Accepted | 2026-09-10 |
| [0049](0049-canonical-prompts-file.md) | One canonical prompts file; no prompts in frontend (serving half superseded — menu UI deleted) | Accepted (amended) | 2026-09-10 |
| [0050](0050-seven-day-file-logging.md) | Seven-day server file logging (rotated app + error logs + request middleware) | Accepted | 2026-09-10 |
| [0051](0051-large-file-refactor-facades.md) | Large-file refactor via facaded packages (batch 1: 10 files, whatsapp exception, 10 phased + menu-text removal) | Accepted | 2026-09-10 |
| [0052](0052-fastest-pytest-suite.md) | Fastest pytest suite (parallel, truncate, no-network) | Accepted | 2026-09-10 |
| [0053](0053-health-liveness-shared-http-client.md) | Health liveness/readiness split + shared HTTP keepalive client | Accepted | 2026-09-11 |
| [0054](0054-dashboard-github-payload-limit.md) | Limit GitHub repository payload on the dashboard | Accepted | 2026-09-11 |
| [0055](0055-cache-first-read-api-snapshots.md) | Cache-first read API snapshots with stale-while-revalidate refresh | Accepted | 2026-09-11 |
| [0056](0056-rebrand-starwaves-to-stride.md) | Rebrand Starwaves to Stride across code, storage keys, native IDs and domains | Accepted | 2026-11-24 |
| [0057](0057-monochrome-white-and-dark-modes.md) | Monochrome design system: only White and Dark modes, every theme preset and color editor removed | Superseded by 0088 | 2026-11-24 |
| [0059](0059-remove-avatar-studio.md) | Remove the Avatar Studio modeling workspace — page, /modeling/projects API, avatar_editor_action tool and editor_context channel | Accepted | 2026-11-24 |
| [0060](0060-remove-neon-glow-layer.md) | Remove the neon glow layer — glow tokens, halo shadows and ambient bloom elements; elevation + solid rings instead | Accepted | 2026-11-24 |
| [0061](0061-brushstroke-brand-mark-mask.md) | Brushstroke "S" brand mark — one transparent master masked in `currentColor`, white-tile app icons | Accepted | 2026-11-24 |
| [0062](0062-snapshot-cache-blocks-on-cold-miss.md) | Snapshot cache blocks on a cold miss | Accepted | 2026-11-24 |
| [0063](0063-bounded-health-probes.md) | Bounded health probes with honest status — 5s per-probe timeout, degraded DB reports degraded, `/health/ready` liveness alias | Accepted | 2026-11-24 |
| [0064](0064-hard-eve-mention-only-whatsapp-replies.md) | Hard `@eve`-only gate for Eve WhatsApp replies — keywords/aliases cannot authorize outbound AI messages on any path (webhook, send, agent tool) | Accepted | 2026-11-24 |
| [0065](0065-auto-collapsing-hover-sidebar.md) | Auto-collapsing hover-expandable sidebar rail — fixed-width rail that overlays content, hover-intent timing, pin state | Accepted | 2026-11-24 |
| [0066](0066-per-file-test-selection.md) | Per-test-file selection in the smart test cache — static import closure per test, guard files invalidate all | Accepted | 2026-11-24 |
| [0067](0067-codebase-deslop-and-modularization.md) | Codebase deslop & modularization — dead-code removal, backend/frontend/Go package splits, layering fixes | Accepted | 2026-11-24 |
| [0068](0068-eve-panel-inline-push-layout.md) | Eve panel: inline push layout with drag resize — panel moved from portal overlay to flex sibling, resizable, width persisted | Accepted | 2026-11-25 |
| [0069](0069-void-theme.md) | Void theme (pure monochrome obsidian palette sampled from reference IDE interface) | Accepted | 2026-11-25 |
| [0070](0070-schedulable-email-webhook-and-mail-redesign.md) | Schedulable email webhook and Mail redesign from Gmail OAuth to Calendar/Todo/Eve Scheduler | Superseded by 0079 | 2026-11-25 |
| [0071](0071-whatsapp-webhook-auto-scheduling.md) | WhatsApp webhook auto-scheduling and notifications — background AI extraction to Todo/Jobs/Hackathons/Eve Schedules | Accepted | 2026-11-25 |
| [0072](0072-remove-dead-twilio-gather-routes.md) | Remove dead Twilio gather/TwiML routes superseded by ConversationRelay | Accepted | 2026-11-25 |
| [0073](0073-remove-unified-models-routes.md) | Remove unused `/models/*` unified model discovery routes | Accepted | 2026-11-25 |
| [0074](0074-parameterize-coding-stats-routes.md) | Parameterize `/stats/competitive-coding/{platform}` and remove unused aggregate | Accepted | 2026-11-25 |
| [0075](0075-landing-editorial-broadsheet-redesign.md) | Editorial Broadsheet landing page redesign (White + Dark monochrome, Inter + JetBrains Mono, 6-section Swiss grid) | Accepted | 2026-11-25 |
| [0076](0076-unify-eve-site-wide-remove-workspace-agent.md) | Remove Workspace-only Eve Agent panel and unify global Eve with site-wide context, actions, and workspace tools | Accepted | 2026-11-25 |
| [0077](0077-unified-ui-shell-page-header-and-primitives.md) | Unified UI shell, PageHeader, and shared primitives (global audit & deslop) | Accepted | 2026-11-25 |
| [0078](0078-notification-sql-persistence-and-cleanup.md) | Notification SQL persistence, device tokens, and cleanup | Accepted | 2026-11-25 |
| [0079](0079-gmail-oauth-integration.md) | Gmail OAuth integration replacing schedulable email webhook | Accepted | 2026-11-29 |
| [0080](0080-void-framed-ide-shell-and-neumorphism.md) | Void framed IDE shell and dark monochrome neumorphism | Accepted | 2026-11-30 |
| [0081](0081-ai-scheduler-timetable-and-intake-architecture.md) | AI Scheduler, timetable engine, unified multi-source intake, and connectors | Accepted | 2026-11-30 |
| [0082](0082-landing-ai-scheduler-broadsheet-reposition.md) | Editorial Broadsheet landing page reposition for AI Scheduler | Accepted | 2026-11-30 |
| [0083](0083-glassmorphism-removal.md) | Remove glassmorphism, enforce opaque monochrome surfaces | Accepted | 2026-11-30 |
| [0084](0084-ui-hierarchy-audit-and-design-system-enforcement.md) | UI hierarchy audit & design system enforcement | Accepted | 2026-11-30 |
| [0085](0085-workspace-feedback-and-reversible-actions.md) | Workspace feedback and reversible actions | Accepted | 2026-12-03 |
| [0086](0086-backend-vm-cicd-pipeline.md) | Unified CI/CD pipeline for backend and VM services | Accepted | 2026-12-05 |
| [0087](0087-linear-style-landing-redesign.md) | Linear-style dark-first monochrome landing page redesign (`linear-*.css`, interactive App Frame, Triage, Timetable Bento, Sources Hub) | Superseded by 0088 | 2026-12-07 |
| [0088](0088-loopsii-tactile-editorial-redesign.md) | Loopsii tactile editorial redesign — Light-first Paper Grid + Drafting Dark + Void preservation, zero violet, floating shell, landing-scoped Lenis+GSAP | Accepted | 2026-12-23 |
| [0058](0058-dashboard-overview-aggregate.md) | Dashboard overview aggregate endpoint | Accepted (renumbered from 0053 — duplicate number) | 2026-09-11 |

## How to add a new ADR

1. Copy `_template.md` to `NNNN-kebab-case-title.md` where `NNNN` is next integer.
2. Fill Status/Context/Decision/Consequences/Alternatives (300–500 words).
3. Add one-line entry to the Index table above.
4. Commit ADR with the code change it justifies; update `context.md` `Last updated` one-liner.

## Context loading

- Tier 0: `opencode.json` preloads `AGENTS.md` + `PROJECT_MAP.md`.
- Tier 1: `PROJECT_MAP.md` for navigation.
- Tier 2: `context.md` for cross-cutting / infra state.
- Tier 3: `Grep` (with `include`) + `Read` targeted files. No `Glob **/*` scans.
- Never use sub-agents — execute directly in the primary session (AGENTS.md §1.6).
