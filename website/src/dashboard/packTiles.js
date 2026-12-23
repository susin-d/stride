/** Column counts the dashboard switches between; dashboard.css picks one by available width. */
export const COLUMN_COUNTS = [5, 4, 3, 2]
/** Grid tracks per row: divisible by every row size, so any row can fill the full width. */
const TRACKS = 60
const WIDE_UNITS = 2

const unitsOf = ({ width }, columns) => {
  if (width === 'full') return columns
  return width === 'wide' ? Math.min(WIDE_UNITS, columns) : 1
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

function rowSpans(tiles, columns) {
  const rows = []
  for (const tile of tiles) {
    const entry = { id: tile.id, units: unitsOf(tile, columns) }
    const row = rows.at(-1)
    if (row && totalUnits(row) + entry.units <= columns) row.push(entry)
    else rows.push([entry])
  }
  balanceLastRow(rows)
  return rows.flatMap((row) => row.map(({ id, units }) => [id, (units * TRACKS) / totalUnits(row)]))
}

/**
 * Lay tiles out in rows that always fill the width. Tiles without data come last, in short
 * rows of their own, so they never stretch to the height of a tile with a chart.
 * Returns the tiles in display order, each with `spans` ({ columnCount: tracks }).
 */
export function packTiles(tiles) {
  const filled = tiles.filter(({ isEmpty }) => !isEmpty)
  const empty = tiles.filter(({ isEmpty }) => isEmpty).map((tile) => ({ ...tile, width: undefined }))
  const spansByCount = COLUMN_COUNTS.map((columns) => [
    columns,
    new Map([...rowSpans(filled, columns), ...rowSpans(empty, columns)]),
  ])
  return [...filled, ...empty].map((tile) => ({
    ...tile,
    spans: Object.fromEntries(spansByCount.map(([columns, spans]) => [columns, spans.get(tile.id)])),
  }))
}
