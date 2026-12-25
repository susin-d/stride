import { describe, expect, it } from 'vitest'
import { SKELETON_VARIANTS, skeletonForPage } from '../skeletonMap'

describe('skeletonForPage', () => {
  it('maps core Stride routes to their matching structural skeleton variant', () => {
    expect(skeletonForPage('scheduler')).toBe('scheduler')
    expect(skeletonForPage('timetable')).toBe('scheduler')
    expect(skeletonForPage('calendar')).toBe('calendar')
    expect(skeletonForPage('dashboard')).toBe('dashboard')
    expect(skeletonForPage('projects')).toBe('cards')
    expect(skeletonForPage('sources')).toBe('cards')
    expect(skeletonForPage('todo')).toBe('list')
    expect(skeletonForPage('payments')).toBe('list')
    expect(skeletonForPage('mails')).toBe('split')
    expect(skeletonForPage('whatsapp')).toBe('split')
    expect(skeletonForPage('chats')).toBe('split')
    expect(skeletonForPage('usage')).toBe('metrics')
    expect(skeletonForPage('stats')).toBe('metrics')
    expect(skeletonForPage('project-detail')).toBe('detail')
    expect(skeletonForPage('document-opener')).toBe('detail')
  })

  it('always returns a supported variant and falls back to list for unknown routes', () => {
    for (const route of ['scheduler', 'dashboard', 'mails', 'unknown-route', '', null, undefined]) {
      expect(SKELETON_VARIANTS).toContain(skeletonForPage(route))
    }
    expect(skeletonForPage('unknown-route')).toBe('list')
  })
})
