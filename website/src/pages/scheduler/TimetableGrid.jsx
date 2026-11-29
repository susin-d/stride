import { useMemo } from 'react'
import { AlertTriangle, Clock3, Lock, Plus, Repeat } from 'lucide-react'

const HOURS = Array.from({ length: 17 }, (_, i) => i + 6) // 06:00 .. 22:00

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
      const key = dayIsoKey(new Date(blk.start_at))
      if (map.has(key)) map.get(key).push(blk)
    }
    return map
  }, [blocks, days])

  return (
    <div className="sched-grid-wrap">
      <div className={`sched-grid ${days.length === 1 ? 'is-day' : 'is-week'}`}>
        <div className="sched-grid-corner" aria-hidden="true">
          <Clock3 size={14} />
        </div>
        {days.map((d) => {
          const isToday = dayIsoKey(d) === dayIsoKey(new Date())
          return (
            <div key={dayIsoKey(d)} className={`sched-day-head ${isToday ? 'is-today' : ''}`}>
              <span>{d.toLocaleDateString(undefined, { weekday: 'short' })}</span>
              <strong>{d.getDate()}</strong>
            </div>
          )
        })}

        <div className="sched-time-gutter" aria-hidden="true">
          {HOURS.map((h) => (
            <div key={h} className="sched-hour-label">
              <span>{formatHour(h)}</span>
            </div>
          ))}
        </div>

        {days.map((d) => {
          const key = dayIsoKey(d)
          const dayBlocks = blocksByDay.get(key) || []
          return (
            <div key={key} className="sched-day-col">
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
                const startMin = Math.max(6 * 60, toMinutesOfDay(blk.start_at))
                const endMin = Math.min(23 * 60, Math.max(startMin + 20, toMinutesOfDay(blk.end_at)))
                const topPct = ((startMin - 6 * 60) / (17 * 60)) * 100
                const heightPct = Math.max(2.6, ((endMin - startMin) / (17 * 60)) * 100)
                const hasConflict = conflictIds.has(blk.id)
                const startLabel = new Date(blk.start_at).toLocaleTimeString(undefined, {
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
                    style={{ '--block-top': `${topPct}%`, '--block-height': `${heightPct}%` }}
                    onClick={() => onSelectBlock(blk)}
                    title={`${blk.title} (${startLabel})`}
                  >
                    <div className="sched-block-head">
                      <span className="sched-block-time">{startLabel}</span>
                      <span className="sched-block-icons">
                        {blk.recurrence_rule && <Repeat size={11} aria-hidden="true" />}
                        {blk.locked && <Lock size={11} aria-hidden="true" />}
                        {hasConflict && <AlertTriangle size={11} aria-hidden="true" />}
                      </span>
                    </div>
                    <strong className="sched-block-title">{blk.title}</strong>
                    <span className="sched-block-source">{blk.source || blk.block_type}</span>
                  </button>
                )
              })}
            </div>
          )
        })}
      </div>
    </div>
  )
}
