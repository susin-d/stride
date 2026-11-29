# 0082 — Editorial Broadsheet Landing Page Reposition for AI Scheduler

- **Status:** Accepted
- **Date:** 2026-11-30

## Context

`website/src/pages/landing/` previously presented Stride as `"PERSONAL OS · EDITION 01"` with Hero, ProductFolio, Eve AI Dossier, System Index, and FAQ centered on a developer workspace/IDE. With Stride pivoting to an AI Timetable & Task Scheduler ingesting all user sources, the public landing page needed to communicate the new value proposition immediately while preserving the monochrome Editorial Broadsheet design system (ADRs 0057, 0060, 0075).

## Decision

- Retained the Editorial Broadsheet CSS architecture (`broadsheet-base.css`, `broadsheet-hero.css`, `broadsheet-sections.css`) and monochrome White/Dark tokens.
- Rebuilt `website/src/pages/landing/data.js` and section components (`Nav.jsx`, `Hero.jsx`, `ProductFolio.jsx`, `Eve.jsx`, `SystemIndex.jsx`, `FAQ.jsx`, `Finale.jsx`) around **AI Scheduler · Timetable OS**:
  - **Hero:** Interactive source-preset switcher (`All Sources`, `Gmail`, `WhatsApp`, `Quick Drop`) updating the live timetable preview and Eve planner command.
  - **ProductFolio:** Four scheduler pillars (`AI Triage Inbox`, `Hourly Timetable`, `Smart Task Queue`, `Connectors & Sync`).
  - **Eve AI Planner:** Tool-loop trace (`find_free_slots`, `plan_timetable`, `rebalance_timetable`, `create_eve_schedule`) and conversational rescheduling transcript.
  - **Source Pipeline & FAQ:** Covers all 8 source/scheduler capabilities, hybrid triage, Quick Drop PDF/image parsing, and two-way Google Calendar privacy.

## Consequences

- Landing page messaging and interactive previews match the in-app `/app/scheduler` default experience without introducing new color palettes or breaking ADR 0057/0060 constraints.
