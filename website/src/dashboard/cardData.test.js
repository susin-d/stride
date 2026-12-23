import { describe, expect, it } from 'vitest'
import {
  activityByDay, applicationStops, countdown, daysUntil, eventMinutes, sortDayEvents, taskSegments, timelineRows, upcomingDays,
} from './cardData'

const day = '2026-03-10'
const at = (hours, minutes = 0) => new Date(2026, 2, 10, hours, minutes).toISOString()

describe('dashboard card data', () => {
  it('reads clock times only from events that have one on that day', () => {
    expect(eventMinutes({ type: 'task', source: { scheduledStart: at(9), scheduledEnd: at(10, 30) } }, day)).toEqual({ from: 540, to: 630 })
    expect(eventMinutes({ type: 'contest', source: { startsAt: at(23, 50) } }, day)).toEqual({ from: 1430, to: 1440 })
    expect(eventMinutes({ type: 'google-calendar', source: { start: day, allDay: true } }, day)).toBeNull()
    expect(eventMinutes({ type: 'hackathon', source: { startsAt: at(9) } }, '2026-03-11')).toBeNull()
    expect(eventMinutes({ type: 'task', source: {} }, day)).toBeNull()
  })

  it('sorts timed events first', () => {
    const events = [
      { id: 'any', type: 'task', source: {} },
      { id: 'late', type: 'task', source: { scheduledStart: at(18) } },
      { id: 'early', type: 'task', source: { scheduledStart: at(8) } },
    ]
    expect(sortDayEvents(events, day).map(({ id }) => id)).toEqual(['early', 'late', 'any'])
  })

  it('lists only upcoming days that have events', () => {
    const index = new Map([['2026-03-12', [1]], ['2026-03-09', [1]], [day, [1, 2]], ['2026-03-11', []]])
    expect(upcomingDays(index, day, 5).map(({ key }) => key)).toEqual([day, '2026-03-12'])
  })

  it('counts down in days and hours, then hours and minutes', () => {
    const now = new Date(2026, 2, 10, 9)
    expect(countdown(new Date(2026, 2, 12, 14), now)).toEqual([{ value: 2, unit: 'd' }, { value: 5, unit: 'h' }])
    expect(countdown(new Date(2026, 2, 10, 10, 15), now)).toEqual([{ value: 1, unit: 'h' }, { value: 15, unit: 'm' }])
    expect(countdown(now, now)).toBeNull()
    expect(countdown('', now)).toBeNull()
  })

  it('counts calendar days, not 24-hour periods', () => {
    expect(daysUntil(new Date(2026, 2, 11, 1), new Date(2026, 2, 10, 23))).toBe(1)
    expect(daysUntil('nope', new Date())).toBeNull()
  })

  it('keeps the route order and puts closed applications last', () => {
    const stops = applicationStops([{ status: 'Rejected' }, { status: 'Offer' }, { status: 'Screening' }])
    expect(stops.map(({ stage }) => stage)).toEqual(['Saved', 'Applied', 'Interview', 'Offer', 'Screening', 'Rejected'])
    expect(stops.at(-1)).toMatchObject({ closed: true, items: [{ status: 'Rejected' }] })
  })

  it('splits tasks by urgency and drops empty groups', () => {
    const tasks = [
      { completed: true, dueDate: '2026-03-01' },
      { completed: false, dueDate: '2026-03-01' },
      { completed: false, dueDate: day },
      { completed: false, dueDate: '' },
    ]
    expect(taskSegments(tasks, day, '2026-03-16').map(({ id, count }) => [id, count]))
      .toEqual([['done', 1], ['week', 1], ['undated', 1], ['overdue', 1]])
  })

  it('counts changes per day, oldest first', () => {
    const days = activityByDay([{ date: at(9) }, { date: at(11) }], new Date(2026, 2, 10, 12), 3)
    expect(days.map(({ key, entries }) => [key, entries.length])).toEqual([['2026-03-08', 0], ['2026-03-09', 0], [day, 2]])
  })

  it('places ranges on an axis from today and skips finished ones', () => {
    const { span, rows } = timelineRows([
      { startsAt: new Date(2026, 2, 1), endsAt: new Date(2026, 2, 2) },
      { startsAt: new Date(2026, 2, 8), endsAt: new Date(2026, 2, 11) },
      { startsAt: new Date(2026, 2, 15), endsAt: new Date(2026, 2, 19) },
    ], new Date(2026, 2, 10))
    expect(span).toBe(10)
    expect(rows.map(({ left, width }) => [left, width])).toEqual([[0, 20], [50, 50]])
  })
})
