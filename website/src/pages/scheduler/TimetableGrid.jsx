import { useMemo } from 'react'
import { AlertTriangle, Clock3, Lock, Plus, Repeat } from 'lucide-react'

const HOURS_PER_DAY = 24
const MINUTES_PER_DAY = HOURS_PER_DAY * 60
const MIN_BLOCK_MINUTES = 20
const ALL_DAY_BLOCK_MINUTES = 60
const HOURS = Array.from({ length: HOURS_PER_DAY }, (_, hour) => hour)

function toMinutesOfDay(iso) {
  const d = new Date(iso)
  return d.getHours() * 60 + d.getMinutes()
}

function formatHour(hour) {
  return `${String(hour).padStart(2, '0')}:00`
}

function dayIsoKey(date) {
  return [
    date.getFullYear(),
    String(date.getMonth() + 1).padStart(2, '0'),
    String(date.getDate()).padStart(2, '0'),
  ].join('-')
}

/** Position of a block within its start day; one that runs past midnight stops at 24:00. */
function blockPlacement({ start_at: startAt, end_at: endAt, all_day: allDay }) {
  if (allDay) return { '--block-left': '0%', '--block-width': `${(ALL_DAY_BLOCK_MINUTES / MINUTES_PER_DAY) * 100}%` }
  const start = Math.min(toMinutesOfDay(startAt), MINUTES_PER_DAY - MIN_BLOCK_MINUTES)
  const endsSameDay = dayIsoKey(new Date(startAt)) === dayIsoKey(new Date(endAt))
  const end = endsSameDay ? Math.max(start + MIN_BLOCK_MINUTES, toMinutesOfDay(endAt)) : MINUTES_PER_DAY
  return {
    '--block-left': `${(start / MINUTES_PER_DAY) * 100}%`,
    '--block-width': `${((end - start) / MINUTES_PER_DAY) * 100}%`,
  }
}

export function TimetableGrid({
  days,
  blocks,
  conflicts,
  onSelectSlot,
  onSelectBlock,
}) {
  const conflictIds = useMemo(
    () => new Set((conflicts || []).map((c) => c.block_id)),
    [conflicts],
  )

  const blocksByDay = useMemo(() => {
    const map = new Map()
    days.forEach((d) => map.set(dayIsoKey(d), []))
    for (const blk of blocks || []) {
      if (!blk.start_at) continue
      if (blk.all_day) {
        const isOnDay = (d) => new Date(blk.start_at) < new Date(d.getFullYear(), d.getMonth(), d.getDate() + 1) && new Date(blk.end_at) > d
        days.filter(isOnDay).forEach((d) => map.get(dayIsoKey(d)).push(blk))
        continue
      }
      const key = dayIsoKey(new Date(blk.start_at))
      if (map.has(key)) map.get(key).push(blk)
    }
    return map
  }, [blocks, days])

  return (
    <div className="sched-grid-wrap">
      <div className={`sched-grid ${days.length === 1 ? 'is-day' : 'is-week'}`}>
        <div className="sched-header-row">
          <div className="sched-grid-corner" aria-hidden="true">
            <Clock3 size={14} />
          </div>
          <div className="sched-time-gutter" aria-hidden="true">
            {HOURS.map((h) => (
              <div key={h} className="sched-hour-label">
                <span>{formatHour(h)}</span>
              </div>
            ))}
            <span className="sched-day-end">{formatHour(HOURS_PER_DAY)}</span>
          </div>
        </div>

        {days.map((d) => {
          const key = dayIsoKey(d)
          const isToday = key === dayIsoKey(new Date())
          const dayBlocks = blocksByDay.get(key) || []
          return (
            <div key={key} className="sched-day-row">
              <div className={`sched-day-head ${isToday ? 'is-today' : ''}`}>
                <span>{d.toLocaleDateString(undefined, { weekday: 'short' })}</span>
                <strong>{d.getDate()}</strong>
              </div>
              <div className="sched-day-track">
                {HOURS.map((h) => (
                  <button
                    key={h}
                    type="button"
                    className="sched-hour-cell"
                    aria-label={`Add block on ${key} at ${formatHour(h)}`}
                    onClick={() => onSelectSlot(d, h)}
                  >
                    <Plus size={12} className="sched-hour-plus" aria-hidden="true" />
                  </button>
                ))}

                {dayBlocks.map((blk) => {
                  const hasConflict = conflictIds.has(blk.id)
                  const startLabel = blk.all_day ? 'All day' : new Date(blk.start_at).toLocaleTimeString(undefined, {
                    hour: '2-digit',
                    minute: '2-digit',
                  })

                  return (
                    <button
                      key={blk.id}
                      type="button"
                      className={`sched-block sched-block--${blk.block_type || 'event'} ${
                        hasConflict ? 'is-conflict' : ''
                      } ${blk.status === 'completed' ? 'is-completed' : ''}`}
                      style={blockPlacement(blk)}
                      onClick={() => onSelectBlock(blk)}
                      title={`${blk.title} (${startLabel})`}
                    >
                      <strong className="sched-block-title">{blk.title}</strong>
                      <div className="sched-block-head">
                        <span className="sched-block-time">{startLabel}</span>
                        <span className="sched-block-icons">
                          {blk.recurrence_rule && <Repeat size={11} aria-hidden="true" />}
                          {blk.locked && <Lock size={11} aria-hidden="true" />}
                          {hasConflict && <AlertTriangle size={11} aria-hidden="true" />}
                        </span>
                      </div>
                      <span className="sched-block-source">{blk.source || blk.block_type}</span>
                    </button>
                  )
                })}
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}
