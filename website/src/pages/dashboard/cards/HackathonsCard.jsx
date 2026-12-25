import { timelineRows } from '../../../dashboard/cardData'

const AXIS_STEPS = 4

const shortDate = (date) => date.toLocaleDateString(undefined, { month: 'short', day: 'numeric' })

/** Compact shared timeline axis + scrollable horizontal range rows for hackathons. */
export function HackathonsCard({ hackathons, now, onOpenHackathon, onOpenAll }) {
  const { span, rows } = timelineRows(hackathons, now)
  if (!rows.length) {
    return (
      <div className="dashboard-widget-empty-row">
        <p className="dashboard-widget-empty">No hackathons ahead.</p>
        {onOpenAll && (
          <button type="button" className="dashboard-empty-action" onClick={onOpenAll}>
            Track one
          </button>
        )}
      </div>
    )
  }

  const axis = Array.from({ length: AXIS_STEPS }, (_, step) => {
    const days = Math.round((span / AXIS_STEPS) * step)
    return step === 0 ? 'Today' : shortDate(new Date(now.getFullYear(), now.getMonth(), now.getDate() + days))
  })

  return (
    <div className="timeline">
      <div className="timeline-axis" aria-hidden="true">
        {axis.map((label) => <span key={label}>{label}</span>)}
      </div>
      <ul className="timeline-list dashboard-card-scroll">
        {rows.map(({ item, left, width }, index) => (
          <li key={item.id}>
            <button type="button" onClick={() => onOpenHackathon(item.id)}>
              <span className="timeline-label">
                <strong>{item.title}</strong>
                <span>{shortDate(new Date(item.startsAt))}{item.mode ? ` · ${item.mode}` : ''}</span>
              </span>
              <span className="timeline-track" aria-hidden="true">
                <i style={{ '--left': `${left}%`, '--width': `${width}%`, '--i': index }} />
              </span>
            </button>
          </li>
        ))}
      </ul>
    </div>
  )
}
