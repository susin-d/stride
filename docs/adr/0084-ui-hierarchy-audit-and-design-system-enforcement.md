# ADR 0084 — UI Hierarchy Audit & Design System Enforcement

## Status

Accepted

- Date: 2026-11-30
- Deciders: @user, @agent
- Tags: `design-system`, `ui-hierarchy`, `layout`, `components`, `tokens`

## Context

An application-wide UI/UX audit across 34 pages and ~120 CSS files uncovered systemic inconsistencies:
- 152 `!important` overrides and accumulated `:has()` parent-selector hacks in `layout-symmetry.css`.
- Hardcoded off-scale font sizes (7px–38px), 10 different font weights (400–850), 21 border-radius values, and off-scale spacing values bypassing `tokens.css`.
- Duplicate page headings (both in-page `PageHeader`/`.page-heading` titles and topbar `currentNav.label`).
- Ad-hoc button styles and redundant button variants (`.accent-button`, `.theme-toggle`).

## Decision

Enforce a unified visual hierarchy and strict design system across all 34 pages (including the Landing page):

- **Typography & Weights:** Enforce the `--text-*` scale (with `--text-4xl: clamp(28px, 3vw, 32px)`) and 5 canonical weight tokens (`--font-weight-light: 400`, `--font-weight-normal: 500`, `--font-weight-medium: 600`, `--font-weight-semibold: 700`, `--font-weight-bold: 800`).
- **Spacing & Radii:** Migrate hardcoded pixel spacing and radii to `--space-*` and `--radius-*` tokens.
- **Minimal Page Headers:** The topbar (`Header.jsx`) is the single source of page identity. `PageHeader` is simplified to a toolbar-only action row; in-page `<h1>` titles are removed so page content starts immediately.
- **Layout Composition:** Replace `:has()` hacks in `layout-symmetry.css` with explicit layout classes on `<main>` in `AppLayout.jsx`: `.layout-flow` (default centered/guttered), `.layout-fullscreen` (edge-to-edge), and `.layout-fixed` (guttered viewport-height).
- **Button Consolidation:** Standardize on 4 canonical button variants: `.primary-button`, `.secondary-button`, `.danger-button`, and `.icon-button`. Remove `.accent-button` and `.theme-toggle`.
- **Badges:** Retain semantic badge hues (`--badge-success`, `--badge-warning`, `--badge-danger`, `--badge-purple`) as functional indicators.

## Consequences

- **Positive:** Predictable layout composition, eliminated `:has()`/cascade fragility, consistent typography/spacing, and cleaner visual hierarchy.
- **Negative / Cost:** Requires systematic migration across ~120 CSS files and 34 pages.
- **Follow-up:** Execute incrementally across Layout, Component, Page, Responsive, and Validation phases.

## Alternatives Considered

| Alternative | Why rejected |
|-------------|--------------|
| Tolerant token enforcement | Allows visual drift to persist |
| Keep in-page titles + topbar titles | Redundant vertical space and competing Level 1/Level 2 headings |
