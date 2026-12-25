/** Column counts the dashboard switches between; dashboard.css picks one by available width. */
export const COLUMN_COUNTS = [5, 4, 3, 2]
/** Grid tracks per row: divisible by every row size, so any row can fill the full width. */
const TRACKS = 60
const WIDE_UNITS = 2

const unitsOf = ({ width }, columns, tileCount) => {
  if (width === 'full') return columns
  if (width === 'wide') {
    // At 3 columns with 7+ cards, keep wide cards at 1 unit so 9 cards pack into 3 clean rows.
    if (columns === 3 && tileCount >= 7) return 1
    return Math.min(WIDE_UNITS, columns)
  }
  return 1
}

const totalUnits = (row) => row.reduce((sum, { units }) => sum + units, 0)

/** Even out the last two rows, so one leftover tile is not stretched across a whole row. */
function balanceLastRow(rows) {
  const last = rows.at(-1)
  const previous = rows.at(-2)
  if (!previous) return
  while (previous.length > 1 && totalUnits(previous) - previous.at(-1).units >= totalUnits(last) + previous.at(-1).units) {
    last.unshift(previous.pop())
  }
}

function buildRows(tiles, columns) {
  const rows = []
  for (const tile of tiles) {
    const entry = { id: tile.id, units: unitsOf(tile, columns, tiles.length) }
    const row = rows.at(-1)
    if (row && totalUnits(row) + entry.units <= columns) row.push(entry)
    else rows.push([entry])
  }
  balanceLastRow(rows)
  return rows
}

/**
 * Weighted desktop row template: gives the top Focus row slightly more vertical room
 * (~1.25fr) while subsequent rows share the remaining height equally (1fr each).
 */
export function rowTemplateForCount(rowCount) {
  if (rowCount <= 1) return 'minmax(0, 1fr)'
  return ['minmax(0, 1.25fr)', ...Array(rowCount - 1).fill('minmax(0, 1fr)')].join(' ')
}

/**
 * Lay tiles out in rows that always fill the width while preserving configured order
 * (empty cards stay inline in their normal slot).
 * Returns `{ tiles, rowTemplates }` where each tile has `spans` ({ columnCount: tracks })
 * and `rowTemplates` maps `--rows-<columns>` to CSS `grid-template-rows` values.
 */
export function packDashboardGrid(tiles) {
  const spansByCount = new Map()
  const rowTemplates = {}

  for (const columns of COLUMN_COUNTS) {
    const rows = buildRows(tiles, columns)
    rowTemplates[`--rows-${columns}`] = rowTemplateForCount(rows.length)
    spansByCount.set(
      columns,
      new Map(rows.flatMap((row) => row.map(({ id, units }) => [id, (units * TRACKS) / totalUnits(row)]))),
    )
  }

  return {
    tiles: tiles.map((tile) => ({
      ...tile,
      spans: Object.fromEntries(COLUMN_COUNTS.map((columns) => [columns, spansByCount.get(columns).get(tile.id)])),
    })),
    rowTemplates,
  }
}

/** Returns packed tiles with per-column track spans. */
export function packTiles(tiles) {
  return packDashboardGrid(tiles).tiles
}
