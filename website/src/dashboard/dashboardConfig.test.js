import { describe, expect, it } from 'vitest'
import { moveDashboardWidget, normalizeDashboardPreferences } from './dashboardConfig'

describe('dashboard layout preferences', () => {
  it('migrates v3 visibility and density without changing the default card order', () => {
    const settings = normalizeDashboardPreferences({ version: 3, hiddenWidgetIds: ['todo'], density: 'compact' })
    expect(settings.version).toBe(4)
    expect(settings.hiddenWidgetIds).toEqual(['todo'])
    expect(settings.density).toBe('compact')
    expect(settings.layout.slice(0, 2).map(({ id }) => id)).toEqual(['today', 'todo'])
  })

  it('keeps valid saved layout entries and fills in missing widgets once', () => {
    const { layout } = normalizeDashboardPreferences({
      layout: [
        { id: 'calendar', section: 'focus', width: 'full' },
        { id: 'calendar', section: 'main', width: 'wide' },
        { id: 'todo', section: 'removed', width: 'invalid' },
      ],
    })
    expect(layout[0]).toMatchObject({ id: 'calendar', section: 'focus', width: 'full' })
    expect(layout[1]).toMatchObject({ id: 'todo', section: 'focus', width: undefined })
    expect(layout.filter(({ id }) => id === 'calendar')).toHaveLength(1)
    expect(layout.some(({ id }) => id === 'today')).toBe(true)
  })

  it('moves a widget only within its current section', () => {
    const { layout } = normalizeDashboardPreferences()
    expect(moveDashboardWidget(layout, layout[0], -1)).toBe(layout)
    expect(moveDashboardWidget(layout, layout[1], 1)).toBe(layout)
    expect(moveDashboardWidget(layout, layout[1], -1).slice(0, 2)).toEqual([layout[1], layout[0]])
  })
})
