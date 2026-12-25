import { calendarDateKey } from '../utils/calendarEvents'

export const MINUTES_PER_DAY = 1440
const MS_PER_MINUTE = 60_000
const DEFAULT_EVENT_MINUTES = 30
const PIPELINE_STAGES = ['Saved', 'Applied', 'Interview', 'Offer']
const CLOSED_STAGE = 'Rejected'

const validDate = (value) => {
  const date = value ? new Date(value) : null
  return date && !Number.isNaN(date.getTime()) ? date : null
}

const minuteOfDay = (date) => date.getHours() * 60 + date.getMinutes()

/** Start and end minutes of a calendar event on one day, or null when it has no clock time that day. */
export function eventMinutes({ type, source }, dayKey) {
  if (source?.allDay || type === 'project' || type === 'job' || type === 'payment') return null
  const start = validDate(source?.scheduledStart ?? source?.startsAt ?? source?.start)
  if (!start || calendarDateKey(start) !== dayKey) return null
  const from = minuteOfDay(start)
  const end = validDate(source.scheduledEnd ?? source.endsAt ?? source.end)
  const length = end && end > start ? (end - start) / MS_PER_MINUTE : DEFAULT_EVENT_MINUTES
  return { from, to: Math.min(from + length, MINUTES_PER_DAY) }
}

/** Today's events in clock order; events without a time come last. */
export function sortDayEvents(events, dayKey) {
  return events
    .map((event) => ({ ...event, minutes: eventMinutes(event, dayKey) }))
    .sort((a, b) => (a.minutes?.from ?? Infinity) - (b.minutes?.from ?? Infinity) || 0)
}

/** The next days that actually have events, so the strip never shows an empty day. */
export function upcomingDays(eventIndex, todayKey, limit) {
  return [...eventIndex.entries()]
    .filter(([key, events]) => key >= todayKey && events.length > 0)
    .sort(([a], [b]) => a.localeCompare(b))
    .slice(0, limit)
    .map(([key, events]) => ({ key, events }))
}

/** Time until a date as two number and unit pairs, or null once it has started or when the date is invalid. */
export function countdown(value, now) {
  const date = validDate(value)
  const minutes = date ? Math.ceil((date - now) / MS_PER_MINUTE) : 0
  if (minutes <= 0) return null
  const days = Math.floor(minutes / MINUTES_PER_DAY)
  const hours = Math.floor((minutes % MINUTES_PER_DAY) / 60)
  return days > 0
    ? [{ value: days, unit: 'd' }, { value: hours, unit: 'h' }]
    : [{ value: hours, unit: 'h' }, { value: minutes % 60, unit: 'm' }]
}

/** Whole calendar days from now until a date; negative once it has passed. */
export function daysUntil(value, now) {
  const date = validDate(value)
  if (!date) return null
  const midnight = (day) => Date.UTC(day.getFullYear(), day.getMonth(), day.getDate())
  return Math.round((midnight(date) - midnight(now)) / (MINUTES_PER_DAY * MS_PER_MINUTE))
}

/**
 * Applications grouped into stops: the fixed route, then any custom status, then closed ones.
 * `unloaded` has the number of further applications per status.
 */
export function applicationStops(jobs, unloaded = {}) {
  const byStatus = new Map(PIPELINE_STAGES.map((stage) => [stage, []]))
  for (const job of jobs) {
    const status = job.status || 'Applied'
    if (!byStatus.has(status)) byStatus.set(status, [])
    byStatus.get(status).push(job)
  }
  for (const status of Object.keys(unloaded)) {
    if (!byStatus.has(status)) byStatus.set(status, [])
  }
  const stops = [...byStatus].map(([stage, items]) => ({
    stage, items, count: items.length + (unloaded[stage] ?? 0), closed: stage === CLOSED_STAGE,
  }))
  return [...stops.filter(({ closed }) => !closed), ...stops.filter(({ closed }) => closed)]
}

/** Sidebar section that owns each calendar event type; imported calendars use the tile's own colour. */
export const EVENT_SECTIONS = {
  task: 'todo',
  project: 'projects',
  job: 'growth',
  contest: 'growth',
  hackathon: 'growth',
  payment: 'payments',
}

const WEEK_DAYS = 7

/** Tasks split by urgency, for the segmented status bar. Empty groups are left out. */
export function taskSegments(tasks, todayKey, weekEndKey, unloadedDone = 0) {
  const groupOf = ({ completed, dueDate }) => {
    if (completed) return 'done'
    if (!dueDate) return 'undated'
    if (dueDate < todayKey) return 'overdue'
    return dueDate <= weekEndKey ? 'week' : 'later'
  }
  const labels = { done: 'Done', week: 'This week', later: 'Later', undated: 'No date', overdue: 'Overdue' }
  return Object.entries(labels)
    .map(([id, label]) => ({ id, label, count: tasks.filter((task) => groupOf(task) === id).length + (id === 'done' ? unloadedDone : 0) }))
    .filter(({ count }) => count > 0)
}

export function weekEndKey(now) {
  return calendarDateKey(new Date(now.getFullYear(), now.getMonth(), now.getDate() + WEEK_DAYS - 1))
}

/** Changes per day for the last days, oldest first: [{ key, entries }]. */
export function activityByDay(entries, now, dayCount) {
  return Array.from({ length: dayCount }, (_, index) => {
    const key = calendarDateKey(new Date(now.getFullYear(), now.getMonth(), now.getDate() - (dayCount - 1 - index)))
    return { key, entries: entries.filter(({ date }) => calendarDateKey(new Date(date)) === key) }
  })
}

/** Position of dated ranges on a shared axis that starts today, in percent. */
export function timelineRows(items, now) {
  const rows = items
    .map((item) => ({ item, from: daysUntil(item.startsAt, now), to: daysUntil(item.endsAt || item.startsAt, now) }))
    .filter(({ from, to }) => from != null && to >= 0)
    .map(({ item, from, to }) => ({ item, from: Math.max(from, 0), to: Math.max(to, from) + 1 }))
  const span = Math.max(WEEK_DAYS, ...rows.map(({ to }) => to))
  return {
    span,
    rows: rows.map(({ item, from, to }) => ({ item, left: (from / span) * 100, width: ((to - from) / span) * 100 })),
  }
}
