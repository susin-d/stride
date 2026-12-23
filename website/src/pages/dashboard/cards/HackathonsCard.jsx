import { timelineRows } from '../../../dashboard/cardData'

const MAX_ROWS = 4
const AXIS_STEPS = 4

const shortDate = (date) => date.toLocaleDateString(undefined, { month: 'short', day: 'numeric' })

/** Hackathons on a shared timeline that starts today. */
export function HackathonsCard({ hackathons, now, onOpenHackathon }) {
  const { span, rows } = timelineRows(hackathons.slice(0, MAX_ROWS), now)
  if (!rows.length) return <p className="dashboard-widget-empty">No hackathons ahead. Track one to see it on the timeline.</p>

  const axis = Array.from({ length: AXIS_STEPS }, (_, step) => {
    const days = Math.round((span / AXIS_STEPS) * step)
    return step === 0 ? 'Today' : shortDate(new Date(now.getFullYear(), now.getMonth(), now.getDate() + days))
  })

  return (
    <div className="timeline">
      <div className="timeline-axis" aria-hidden="true">{axis.map((label) => <span key={label}>{label}</span>)}</div>
      <ul>
        {rows.map(({ item, left, width }, index) => (
          <li key={item.id}>
            <button type="button" onClick={() => onOpenHackathon(item.id)}>
              <span className="timeline-label">
                <strong>{item.title}</strong>
                <span>{shortDate(new Date(item.startsAt))}{item.mode ? `, ${item.mode}` : ''}</span>
              </span>
              <span className="timeline-track">
                <i style={{ '--left': `${left}%`, '--width': `${width}%`, '--i': index }} />
              </span>
            </button>
          </li>
        ))}
      </ul>
    </div>
  )
}
