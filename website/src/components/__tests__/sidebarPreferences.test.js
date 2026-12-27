import { describe, expect, it } from 'vitest'
import { moveItem, sidebarGroups } from '../sidebarPreferences'

const items = [
  { id: 'dashboard', group: 'Home' }, { id: 'ai', group: 'Home' },
  { id: 'a', group: 'Work' }, { id: 'b', group: 'Work' }, { id: 'c', group: 'Work' },
  { id: 'setting', group: 'Account' },
]
const visible = groups => groups.flatMap(group => group.items.filter(item => !item.hidden).map(item => item.id))

describe('sidebar preferences', () => {
  it('restores the default navigation for malformed or reset preferences', () => {
    for (const value of [null, {}, { order: {}, hidden: 'a' }]) {
      expect(visible(sidebarGroups(items, value))).toEqual(items.map(item => item.id))
    }
  })

  it('drops stale and duplicate IDs, adds new items and protects required links', () => {
    const groups = sidebarGroups(items, { order: ['b', 'gone', 'b'], hidden: ['dashboard', 'setting', 'a'] })
    expect(visible(groups)).toEqual(['dashboard', 'ai', 'b', 'c', 'setting'])
  })

  it('moves a shortcut only within its own section without losing hidden links', () => {
    const groups = sidebarGroups(items, { hidden: ['a'] })
    const order = moveItem(groups, 'Work', 2, -1)
    expect(order).toEqual(['dashboard', 'ai', 'a', 'c', 'b', 'setting'])
    expect(visible(sidebarGroups(items, { hidden: ['a'], order }))).toEqual(['dashboard', 'ai', 'c', 'b', 'setting'])
    expect(moveItem(groups, 'Work', 0, -1)).toEqual(items.map(item => item.id))
  })
})
