import { useEffect, useMemo, useRef, useState } from 'react'
import { AlertTriangle, Lock, Plus, Repeat } from 'lucide-react'

const HOURS_PER_DAY = 24
const MINUTES_PER_DAY = HOURS_PER_DAY * 60
const MIN_BLOCK_MINUTES = 25
const HOUR_HEIGHT_PX = 60
const HOURS = Array.from({ length: HOURS_PER_DAY }, (_, hour) => hour)

function toMinutesOfDay(iso) {
  const d = new Date(iso)
  return d.getHours() * 60 + d.getMinutes()
}

function formatHour(hour) {
  return `${String(hour).padStart(2, '0')}:00`
}

function formatTimeRange(startIso, endIso) {
  const fmt = (iso) => new Date(iso).toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' })
  if (!endIso) return fmt(startIso)
  return `${fmt(startIso)} – ${fmt(endIso)}`
}

function dayIsoKey(date) {
  return [
    date.getFullYear(),
    String(date.getMonth() + 1).padStart(2, '0'),
    String(date.getDate()).padStart(2, '0'),
  ].join('-')
}

function getTimeZoneAbbr() {
  try {
    const parts = new Intl.DateTimeFormat(undefined, { timeZoneName: 'short' }).formatToParts(new Date())
    return parts.find((p) => p.type === 'timeZoneName')?.value || 'LOC'
  } catch {
    return 'LOC'
  }
}

/** Assigns side-by-side columns to overlapping timed blocks within a single day. */
function layoutDayBlocks(dayBlocks) {
  const items = dayBlocks
    .map((blk) => {
      const start = Math.min(toMinutesOfDay(blk.start_at), MINUTES_PER_DAY - MIN_BLOCK_MINUTES)
      const endsSameDay = dayIsoKey(new Date(blk.start_at)) === dayIsoKey(new Date(blk.end_at))
      const end = endsSameDay ? Math.max(start + MIN_BLOCK_MINUTES, toMinutesOfDay(blk.end_at)) : MINUTES_PER_DAY
      return { blk, start, end, col: 0, colCount: 1 }
    })
    .sort((a, b) => a.start - b.start || b.end - a.end)

  // Group into connected overlap clusters
  let cluster = []
  let clusterEnd = -1

  const flushCluster = () => {
    if (!cluster.length) return
    const colEnds = []
    for (const item of cluster) {
      let placed = -1
      for (let i = 0; i < colEnds.length; i++) {
        if (colEnds[i] <= item.start) {
          placed = i
          break
        }
      }
      if (placed === -1) {
        placed = colEnds.length
        colEnds.push(item.end)
      } else {
        colEnds[placed] = item.end
      }
      item.col = placed
    }
    const total = colEnds.length
    for (const item of cluster) item.colCount = total
    cluster = []
    clusterEnd = -1
  }

  for (const item of items) {
    if (cluster.length && item.start >= clusterEnd) {
      flushCluster()
    }
    cluster.push(item)
    clusterEnd = Math.max(clusterEnd, item.end)
  }
  flushCluster()
  return items
}

function parseWorkHour(value, fallback) {
  if (typeof value === 'number' && Number.isFinite(value)) return value
  if (typeof value === 'string') {
    const [h] = value.split(':')
    const parsed = Number(h)
    if (Number.isFinite(parsed)) return parsed
  }
  return fallback
}

export function TimetableGrid({
  days,
  blocks,
  conflicts,
  preferences,
  onSelectSlot,
  onSelectBlock,
}) {
  const scrollRef = useRef(null)
  const hasScrolledRef = useRef(false)
  const [now, setNow] = useState(() => new Date())

  const tzLabel = useMemo(() => getTimeZoneAbbr(), [])
  const workStart = useMemo(() => parseWorkHour(preferences?.work_start_hour ?? preferences?.work_start, 9), [preferences])
  const workEnd = useMemo(() => parseWorkHour(preferences?.work_end_hour ?? preferences?.work_end, 18), [preferences])

  useEffect(() => {
    const id = window.setInterval(() => setNow(new Date()), 60_000)
    return () => window.clearInterval(id)
  }, [])

  // Auto-scroll once on mount to just before working hours or current time
  useEffect(() => {
    if (hasScrolledRef.current || !scrollRef.current) return
    hasScrolledRef.current = true
    const currentHour = now.getHours()
    const targetHour = currentHour >= 6 && currentHour <= 21
      ? Math.max(0, Math.min(workStart - 1, currentHour - 1))
      : Math.max(0, workStart - 1)
    scrollRef.current.scrollTop = targetHour * HOUR_HEIGHT_PX
  }, [now, workStart])

  const conflictIds = useMemo(
    () => new Set((conflicts || []).map((c) => c.block_id)),
    [conflicts],
  )

  const { timedByDay, allDayByDay, hasAllDay } = useMemo(() => {
    const timed = new Map()
    const allDay = new Map()
    let anyAllDay = false
    days.forEach((d) => {
      const k = dayIsoKey(d)
      timed.set(k, [])
      allDay.set(k, [])
    })
    for (const blk of blocks || []) {
      if (!blk.start_at) continue
      if (blk.all_day) {
        const isOnDay = (d) =>
          new Date(blk.start_at) < new Date(d.getFullYear(), d.getMonth(), d.getDate() + 1) &&
          new Date(blk.end_at) > d
        days.filter(isOnDay).forEach((d) => {
          allDay.get(dayIsoKey(d)).push(blk)
          anyAllDay = true
        })
        continue
      }
      const key = dayIsoKey(new Date(blk.start_at))
      if (timed.has(key)) timed.get(key).push(blk)
    }
    return { timedByDay: timed, allDayByDay: allDay, hasAllDay: anyAllDay }
  }, [blocks, days])

  const todayKey = dayIsoKey(now)
  const nowMinutes = now.getHours() * 60 + now.getMinutes()
  const nowTopPct = (nowMinutes / MINUTES_PER_DAY) * 100
  const isDayView = days.length === 1

  return (
    <div className={`sched-cal ${isDayView ? 'is-day' : 'is-week'}`}>
      {/* Sticky day headers */}
      <div className="sched-cal-header">
        <div className="sched-cal-tz" title="Local timezone">
          {tzLabel}
        </div>
        <div className="sched-cal-day-headers" style={{ '--day-count': days.length }}>
          {days.map((d) => {
            const key = dayIsoKey(d)
            const isToday = key === todayKey
            return (
              <div key={key} className={`sched-cal-day-head ${isToday ? 'is-today' : ''}`}>
                <span className="sched-cal-weekday">
                  {d.toLocaleDateString(undefined, { weekday: isDayView ? 'long' : 'short' })}
                </span>
                <strong className="sched-cal-daynum">{d.getDate()}</strong>
              </div>
            )
          })}
        </div>
      </div>

      {/* Compact all-day strip (only shown when all-day items exist) */}
      {hasAllDay && (
        <div className="sched-cal-allday">
          <div className="sched-cal-allday-label">All day</div>
          <div className="sched-cal-allday-cols" style={{ '--day-count': days.length }}>
            {days.map((d) => {
              const key = dayIsoKey(d)
              const items = allDayByDay.get(key) || []
              return (
                <div key={key} className="sched-cal-allday-cell">
                  {items.map((blk) => (
                    <button
                      key={blk.id}
                      type="button"
                      className={`sched-allday-chip sched-block--${blk.block_type || 'event'} ${
                        blk.status === 'completed' ? 'is-completed' : ''
                      }`}
                      onClick={() => onSelectBlock(blk)}
                      title={blk.title}
                    >
                      <span className="sched-block-dot" aria-hidden="true" />
                      <span>{blk.title}</span>
                    </button>
                  ))}
                </div>
              )
            })}
          </div>
        </div>
      )}

      {/* Scrollable 24-hour vertical grid */}
      <div className="sched-cal-scroll" ref={scrollRef}>
        <div className="sched-cal-body">
          {/* Left time gutter */}
          <div className="sched-cal-gutter" aria-hidden="true">
            {HOURS.map((h) => (
              <div key={h} className="sched-cal-gutter-hour">
                {h > 0 && <span>{formatHour(h)}</span>}
              </div>
            ))}
          </div>

          {/* Day columns */}
          <div className="sched-cal-cols" style={{ '--day-count': days.length }}>
            {days.map((d) => {
              const key = dayIsoKey(d)
              const isToday = key === todayKey
              const positioned = layoutDayBlocks(timedByDay.get(key) || [])

              return (
                <div key={key} className={`sched-cal-col ${isToday ? 'is-today' : ''}`}>
                  {/* Interactive hour slots */}
                  {HOURS.map((h) => {
                    const isOffHours = h < workStart || h >= workEnd
                    return (
                      <button
                        key={h}
                        type="button"
                        className={`sched-cal-slot ${isOffHours ? 'is-off-hours' : ''}`}
                        aria-label={`Add block on ${key} at ${formatHour(h)}`}
                        onClick={() => onSelectSlot(d, h)}
                      >
                        <span className="sched-cal-slot-hint" aria-hidden="true">
                          <Plus size={11} />
                          <span>{formatHour(h)}</span>
                        </span>
                      </button>
                    )
                  })}

                  {/* Live current-time indicator */}
                  {isToday && (
                    <div
                      className="sched-now-line"
                      style={{ '--now-top': `${nowTopPct}%` }}
                      aria-hidden="true"
                    >
                      <span className="sched-now-dot" />
                    </div>
                  )}

                  {/* Positioned event blocks */}
                  {positioned.map(({ blk, start, end, col, colCount }) => {
                    const hasConflict = conflictIds.has(blk.id)
                    const durationMins = end - start
                    const isCompact = durationMins <= 40
                    const timeLabel = formatTimeRange(blk.start_at, blk.end_at)
                    const topPct = (start / MINUTES_PER_DAY) * 100
                    const heightPct = (durationMins / MINUTES_PER_DAY) * 100
                    const widthPct = 100 / colCount
                    const leftPct = col * widthPct

                    return (
                      <button
                        key={blk.id}
                        type="button"
                        className={`sched-block sched-block--${blk.block_type || 'event'} ${
                          hasConflict ? 'is-conflict' : ''
                        } ${blk.status === 'completed' ? 'is-completed' : ''} ${
                          isCompact ? 'is-compact' : ''
                        }`}
                        style={{
                          '--block-top': `${topPct}%`,
                          '--block-height': `${heightPct}%`,
                          '--block-left': `${leftPct}%`,
                          '--block-width': `${widthPct}%`,
                        }}
                        onClick={() => onSelectBlock(blk)}
                        title={`${blk.title} (${timeLabel})`}
                      >
                        <div className="sched-block-top">
                          <span className="sched-block-dot" aria-hidden="true" />
                          <strong className="sched-block-title">{blk.title}</strong>
                          <span className="sched-block-icons">
                            {blk.recurrence_rule && <Repeat size={10} aria-hidden="true" />}
                            {blk.locked && <Lock size={10} aria-hidden="true" />}
                            {hasConflict && <AlertTriangle size={10} aria-hidden="true" />}
                          </span>
                        </div>
                        {!isCompact && (
                          <span className="sched-block-time">{timeLabel}</span>
                        )}
                      </button>
                    )
                  })}
                </div>
              )
            })}
          </div>
        </div>
      </div>
    </div>
  )
}
