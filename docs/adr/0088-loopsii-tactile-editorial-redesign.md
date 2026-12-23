# ADR 0088 — Loopsii Tactile Editorial Redesign

## Status

Accepted — Supersedes [ADR-0057](0057-monochrome-white-and-dark-modes.md) and [ADR-0087](0087-linear-style-landing-redesign.md)

- Date: 2026-12-23
- Deciders: user (explicitly requested whole-site Loopsii redesign and teamwork multi-agent execution per `AGENTS.md` §1.6 exception)
- Tags: `frontend`, `design-system`, `tokens`, `landing`, `shell`, `motion`

## Context

Stride previously enforced a strict monochrome palette and dark-first default (ADR 0057) paired with a Linear-style dark landing page (ADR 0087). While clean, tone-only surfaces obscured module wayfinding across 20+ product areas and flattened the landing page, public entry flows, and workspace shell. The user requested a whole-site tactile editorial redesign inspired by Loopsii, executed via a teamwork multi-agent pipeline (`AGENTS.md` §1.6).

## Decision

- **Light-first Loopsii Paper + Drafting Dark + Preserved Void:** Default fresh visitors to **Light — Paper Grid** (`#F4F7FB` canvas with a `28px` `#E2E8F0` drafting grid, `#FFFFFF` elevated cards, `#111418` ink) paired with **Dark — Drafting Grid** (`#0F131A` canvas, `#1E2633` grid, `#161C26` cards, `#F8FAFC` ink). Keep **Void — Obsidian IDE** (`html.void-theme` in `void.css` and `void-shell.css`) intact with its full-height framed IDE shell.
- **Chromatic accents with zero violet:** Introduce warm Orange (`#FF6B35`), Cobalt Blue (`#2563EB`), Lime (`#65A30D` / `#A3E635`), and Sage (`#4D7C6F`) accents and per-module `--module-*` tokens. Preserve legacy token names (`--color-purple`, `--badge-purple`) remapped to terracotta/cobalt so existing CSS and backend allowlists remain intact with zero violet/lavender anywhere.
- **Typography & grid isolation:** Load `Plus Jakarta Sans` (new default), `Instrument Serif` (italic display accents), `Caveat` (handwritten annotations), and `JetBrains Mono` in `website/index.html` and `tokens.css`. Scope `--canvas-grid-bg` exclusively to `html:not(.void-theme) .app-shell`, `.public-page`, and `.auth-cinematic`, keeping `body`, `.avatar-overlay-root`, and `void-theme` grid-free.
- **Floating tactile shell:** Render desktop `.sidebar` as a `12px`-inset floating rounded dock (`border-radius: 20px`) while preserving ADR 0065 `sidebarHoverIntent.js` timings/pin behavior, `.topbar` as a floating capsule with an explicit Light/Dark toggle, and `.mobile-tabbar` as a 4-column floating pill dock.
- **Landing-scoped Lenis + GSAP motion & real-data boundary:** Scope `lenis` + `gsap` (`ScrollTrigger`) strictly to `LandingPage` (with `prefers-reduced-motion` fallback and synchronous unmount cleanup). Keep `/app/*` strictly wired to real API data (`AGENTS.md` §1.8).

## Consequences

- **Positive:** Immediate visual hierarchy and module color-coding across navigation, cards, badges, and public entry pages; crisp Light/Dark parity without breaking Void IDE or the transparent Tauri avatar overlay.
- **Negative / Cost:** Requires updating hardcoded monochrome hexes across app stylesheets and maintaining the `Void` shell resets in `void-shell.css`.
- **Follow-up:** Complete Milestones 2–4 (Landing Page + `design-taste-frontend` gate, Public Entry flows, and Flagship App Pages + CSS sweep) and update `context.md` / `CHANGELOG.md`.

## Alternatives Considered

| Alternative | Why rejected |
|-------------|--------------|
| Keep ADR 0057 monochrome and restyle spacing only | Leaves module wayfinding and public presentation flat |
| Retire Void mode entirely | Users rely on Void's framed obsidian IDE workspace |
| Apply Lenis smooth scroll globally | Risks breaking Monaco IDE and virtualized app panes |

## References

- `website/index.html`, `website/src/styles/tokens.css`, `website/src/themes/themeApplicator.js`
- `website/src/styles/themes/{index.css,dark.css,void.css,void-shell.css}`
- `website/src/components/{Header.jsx,Sidebar.jsx,MobileTabBar.jsx}`
