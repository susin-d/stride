import { describe, expect, it } from 'vitest'
import { COLUMN_COUNTS, packTiles } from './packTiles'

const tiles = (...ids) => ids.map((id) => ({ id }))
const spans = (packed, columns) => packed.map((tile) => tile.spans[columns])

/** Fails when any row stops short of, or runs past, the 60 tracks. */
function expectFullRows(packed, columns) {
  let used = 0
  for (const span of spans(packed, columns)) {
    used += span
    expect(used).toBeLessThanOrEqual(60)
    if (used === 60) used = 0
  }
  expect(used).toBe(0)
}

describe('packTiles', () => {
  it('fills every row for any number and mix of tiles', () => {
    const widths = [undefined, 'wide', 'full', 'narrow', undefined, 'wide', undefined, undefined, undefined]
    for (let count = 1; count <= widths.length; count += 1) {
      const mixed = widths.slice(0, count).map((width, index) => ({ id: index, width, isEmpty: index % 4 === 3 }))
      for (const columns of COLUMN_COUNTS) expectFullRows(packTiles(mixed), columns)
    }
  })

  it('does not leave one tile alone on the last row', () => {
    expect(spans(packTiles(tiles('a', 'b', 'c', 'd', 'e')), 4)).toEqual([20, 20, 20, 30, 30])
  })

  it('puts empty tiles last in rows of their own', () => {
    const packed = packTiles([{ id: 'a' }, { id: 'b', width: 'full', isEmpty: true }, { id: 'c' }, { id: 'd', isEmpty: true }])
    expect(packed.map(({ id }) => id)).toEqual(['a', 'c', 'b', 'd'])
    expect(spans(packed, 4)).toEqual([30, 30, 30, 30])
  })

  it('gives wide tiles twice the space and full tiles a whole row', () => {
    const packed = packTiles([{ id: 'a', width: 'wide' }, { id: 'b' }, { id: 'c' }, { id: 'd', width: 'full' }])
    expect(spans(packed, 4)).toEqual([30, 15, 15, 60])
  })
})
