import { describe, expect, it } from 'vitest'
import { applicationStops, taskSegments } from './cardData'
import { NO_OVERFLOW, overviewOverflow, unloadedRepositories } from './overflow'

const page = (items) => ({ items })

describe('dashboard totals', () => {
  it('counts what exists beyond the loaded records', () => {
    const overview = {
      todos: page([{ completed: false }]),
      projects: page([{}, {}]),
      jobs: page([{ status: 'Applied' }]),
      hackathons: page([{}]),
      contests: page([{ platformId: 'leetcode' }, { platformId: 'codechef' }]),
      notifications: page([{ unread: true }, { unread: false }]),
      totals: {
        completed_todos: 4,
        projects: 9,
        jobs_by_status: { Applied: 3, Offer: 2 },
        hackathons: 1,
        contests_by_platform: { leetcode: 5, codechef: 7 },
        unread_notifications: 6,
      },
    }
    expect(overviewOverflow(overview, ['leetcode'])).toEqual({
      completedTasks: 4, projects: 7, jobsByStatus: { Applied: 2, Offer: 2 }, hackathons: 0, contests: 4, unreadNotifications: 5,
    })
    expect(overviewOverflow({}, [])).toEqual(NO_OVERFLOW)
  })

  it('adds unloaded records to the cards', () => {
    const stops = applicationStops([{ status: 'Applied' }], { Applied: 2, Screening: 1 })
    expect(stops.filter(({ count }) => count).map(({ stage, count }) => [stage, count])).toEqual([['Applied', 3], ['Screening', 1]])
    expect(taskSegments([], '2026-03-10', '2026-03-16', 4)).toEqual([{ id: 'done', label: 'Done', count: 4 }])
  })

  it('counts repositories that were not loaded', () => {
    expect(unloadedRepositories([{ source: 'github' }, { source: 'manual' }], 10)).toBe(9)
    expect(unloadedRepositories([], undefined)).toBe(0)
  })
})
