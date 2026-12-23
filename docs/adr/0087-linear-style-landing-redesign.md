# ADR 0087: Linear-Style Landing Page Redesign

- **Status**: Superseded by [ADR-0088](0088-loopsii-tactile-editorial-redesign.md) (previously superseded ADR 0075, ADR 0082)
- **Date**: 2026-12-07

## Context

Stride's public landing page (`/`) previously used an Editorial Broadsheet layout (`broadsheet-*.css` + `ProductFolio`, `SystemIndex`, `Finale`). To better showcase Stride's AI timetable, multi-source intake triage, and Eve AI Planner in a high-craft dark-first software aesthetic inspired by `linear.app`, we redesigned the landing page while strictly preserving Stride's monochrome design system (ADR 0057: Dark + White modes, zero violet/lavender) and `design-taste-frontend` standards.

## Decision

1. **Monochrome Linear Aesthetic (`linear-base.css`, `linear-hero.css`, `linear-sections.css`)**:
   - Default Dark obsidian surfaces (`#08090a`, `#0f1012`, `#15171a`) with crisp `1px` hairlines (`rgba(255,255,255,0.08)`), tight `Inter` display tracking (`-0.035em` on `h1`), and `JetBrains Mono` metadata.
   - Full White mode support via `html:not(.dark-theme)` and the existing `THEME_MODE_KEY` toggle.
   - Zero violet or lavender tints; third-party integration icons (Gmail, WhatsApp, Google Calendar, Slack, Notion, Discord) render in their official full colours.
2. **Product-Led Interactive Sections (`website/src/pages/landing/sections/`)**:
   - `Nav.jsx`: Translucent sticky bar (`56px`) with section spy, theme toggle, and mobile drawer.
   - `Hero.jsx`: Editorial headline, dual CTAs, and a full-width interactive **Stride App Frame** with live source filter tabs (`All Sources`, `Gmail`, `WhatsApp`, `Quick Drop`).
   - `IntakeShowcase.jsx`: Interactive **AI Triage Inbox** with Approve/Dismiss state transitions.
   - `TimetableBento.jsx`: Interactive **Hourly Timetable** with an Auto-Slot toggle that visibly packs queued tasks into open windows.
   - `EveSection.jsx`: Deterministic Eve session + tool execution trace + 3-column capability strip.
   - `SourcesHub.jsx`: Pulsing hub-and-spoke diagram with real full-colour integration icons + 4×2 hairline capability matrix.
   - `FAQ.jsx` & `Footer.jsx`: Quiet hairline accordion, closing CTA, and structured multi-column footer.

## Consequences

- **Positive**: Clearer first-screen product demonstration, interactive proof of triage and auto-slotting, modular < 250-line section files, and zero obsolete broadsheet CSS.
- **Trade-offs**: Interactive landing states are self-contained previews in `data.js` rather than live authenticated API calls, keeping `/` fast and public.

## Alternatives Considered

- **Incremental restyle of `broadsheet-*.css`**: Rejected because the broadsheet layout's newspaper grid conflicted with Linear's full-width product-frame and bento hierarchy.
