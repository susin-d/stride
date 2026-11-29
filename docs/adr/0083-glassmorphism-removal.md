# ADR 0083 — Remove Glassmorphism, Enforce Opaque Monochrome Surfaces

## Status

Accepted — supersedes [ADR-0010](./0010-glassmorphism-design-system.md)

- Date: 2026-11-30
- Deciders: @user, @agent
- Tags: `design-system`, `css`, `monochrome`, `tokens`

## Context

The Stride design system combined a strictly monochrome neutral ladder (ADR 0057) with a frosted-glass layer (ADR 0010: `--glass-*` tokens, `backdrop-filter: blur()`, semi-transparent backgrounds). In practice, translucent surfaces competed visually with the tonal hierarchy of opaque surfaces, added unnecessary visual noise, and forced theme-specific overrides (like `void.css` flattening glass back to solid obsidian).

## Decision

Remove all glassmorphism tokens, `glassmorphism.css`, and `backdrop-filter` surface effects across the application:

- Delete `website/src/styles/glassmorphism.css` and remove its import from `website/src/App.css`.
- Remove all `--glass-*` custom properties from `tokens.css`, `themes/dark.css`, and `themes/void.css`.
- Remove `.glass-panel` from `utilities.css` and migrate remaining component/page `backdrop-filter` and `var(--glass-*)` usages to opaque `--bg-*` tokens.
- Convey depth exclusively through the shadow scale (`--shadow-sm`, `--shadow-md`, `--shadow-lg`, `--shadow-surface`, `--shadow-lifted`) and border tokens (`--border-color`, `--border-light`, `--border-heavy`).
- Keep `--bg-backdrop` (solid semi-opaque scrim) for modal overlays without blur.

## Consequences

- **Positive:** Clearer visual hierarchy, stronger contrast on White/Dark/Void themes, no compositing overhead from `backdrop-filter`, and a single opaque surface language.
- **Negative / Cost:** Surfaces appear flatter where blur previously existed; shadows and borders must carry elevation cleanly.
- **Follow-up:** Migrate remaining component and page CSS files referencing `--glass-*` or `backdrop-filter` during the component and page refactoring phases.

## Alternatives Considered

| Alternative | Why rejected |
|-------------|--------------|
| Keep glassmorphism as-is | Competes with monochrome hierarchy and adds visual noise |
| Keep glass only on modals/overlays | Mixed surface language creates inconsistency |
