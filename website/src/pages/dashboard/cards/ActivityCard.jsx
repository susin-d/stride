import { activityByDay } from '../../../dashboard/cardData'

const DAY_COUNT = 14
const MAX_DOTS = 6
const MAX_LISTED = 3
const SECTIONS = { documents: 'documents', 'project-detail': 'projects', jobs: 'growth' }

/** Dot plot of the last two weeks: every dot is one change, in its section's colour. */
export function ActivityCard({ entries, now, onNavigate }) {
  if (!entries.length) return <p className="dashboard-widget-empty">No changes yet. Your latest edits show here.</p>
  const days = activityByDay(entries, now, DAY_COUNT)
  const total = days.reduce((sum, day) => sum + day.entries.length, 0)

  return (
    <div className="activity-card">
      <p className="tile-figure"><strong>{total}</strong><span>{total === 1 ? 'change' : 'changes'} in two weeks</span></p>
      <div className="dot-plot" aria-hidden="true">
        {days.map(({ key, entries: changes }, index) => (
          <span key={key} style={{ '--i': index }}>
            {changes.length === 0 && <i className="is-empty" />}
            {changes.slice(0, MAX_DOTS).map((change) => <i key={change.id} data-event-section={SECTIONS[change.destination]} />)}
          </span>
        ))}
      </div>
      <ul className="activity-list">
        {entries.slice(0, MAX_LISTED).map((entry) => (
          <li key={entry.id} data-event-section={SECTIONS[entry.destination]}>
            <button type="button" onClick={() => onNavigate(entry.destination, entry.destinationId)}>
              <strong>{entry.title}</strong>
              <time>{entry.badge}</time>
            </button>
          </li>
        ))}
      </ul>
    </div>
  )
}
