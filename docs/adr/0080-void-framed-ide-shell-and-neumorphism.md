# ADR 0080: Void Framed IDE Shell and Dark Monochrome Neumorphism

- **Status:** Accepted
- **Date:** 2026-11-30
- **Extends:** [ADR 0069](0069-void-theme.md), [ADR 0057](0057-monochrome-white-and-dark-modes.md)

## Context
ADR 0069 introduced the `void` theme (`website/src/styles/themes/void.css`) with monochrome obsidian tokens, but it only swapped CSS variables. Because `App.css` loads `glassmorphism.css` last, `void-theme` still inherited frosted-glass blur, an edge-to-edge layout, and high-contrast solid white active sidebar items rather than the framed IDE shell and soft tactile depth of the reference design.

## Decision
1. **Recalibrate Shell vs. Canvas Depth (`void.css`)**: Invert the surface hierarchy so the outer shell (`--void-shell-bg: #161616`) frames a deeper, receded main canvas (`--bg-primary: #0d0d0d`).
2. **Dark Monochrome Neumorphism Tokens (`void.css`)**: Introduce `--neu-surface-raised`, `--neu-surface-pill`, `--neu-surface-well`, `--neu-shadow-raised`, `--neu-shadow-lifted`, `--neu-shadow-inset`, and `--neu-shadow-pill` on the neutral obsidian ramp.
3. **Scoped Shell & Component Layer (`void-shell.css`)**: Import `website/src/styles/themes/void-shell.css` at the end of `website/src/App.css` (after `glassmorphism.css`) scoped strictly to `html.void-theme`:
   - Flatten `.app-shell`, `.sidebar`, and `.topbar` to `#161616` with no `backdrop-filter` or heavy dividers.
   - On desktop (`min-width: 901px`), frame `.app-body` as an inset rounded (`12px`) `#0d0d0d` panel with a `1px solid #242424` border and soft inner depth.
   - Style active sidebar `.nav-item.active` as extruded dark pills (`--neu-surface-pill`), cards/composers as raised neumorphic surfaces, inputs/search wells as recessed inset wells, and `.primary-button` as high-contrast white pills (`#ffffff` / `#0d0d0d` ink).
4. **Preserve White & Dark**: White and Dark modes remain unchanged; `Dark` remains the default for fresh visitors.

## Consequences
- `void-theme` achieves the framed IDE layout and tactile dark neumorphism without affecting White/Dark modes or duplicating layout JSX.
- Keeping `void-shell.css` as a dedicated post-glassmorphism stylesheet maintains `One File = One Feature` and avoids `!important` overrides.

## Alternatives Considered
- **Applying the framed canvas to all modes:** Rejected to keep White and Dark modes stable and faithful to ADR 0057.
- **Adding a 4th theme mode:** Rejected; upgrading `void` avoids mode proliferation.
