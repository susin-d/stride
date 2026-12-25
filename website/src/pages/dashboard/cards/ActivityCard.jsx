import { activityByDay } from '../../../dashboard/cardData'

const DAY_COUNT = 14
const SECTIONS = { documents: 'documents', 'project-detail': 'projects', jobs: 'growth' }

/** Compact 14-day activity sparkbar + scrollable recent changes list. */
export function ActivityCard({ entries, now, onNavigate, onUpload }) {
  if (!entries.length) {
    return (
      <div className="dashboard-widget-empty-row">
        <p className="dashboard-widget-empty">No recent changes.</p>
        {onUpload && (
          <button type="button" className="dashboard-empty-action" onClick={onUpload}>
            Upload doc
          </button>
        )}
      </div>
    )
  }

  const days = activityByDay(entries, now, DAY_COUNT)
  const peak = Math.max(1, ...days.map((day) => day.entries.length))

  return (
    <div className="activity-card">
      <div className="activity-spark" aria-hidden="true">
        {days.map(({ key, entries: changes }, index) => {
          const height = changes.length ? Math.max(24, Math.round((changes.length / peak) * 100)) : 12
          const leadSection = changes[0] ? SECTIONS[changes[0].destination] : undefined
          return (
            <span key={key} title={`${key}: ${changes.length}`}>
              <i
                className={changes.length === 0 ? 'is-empty' : ''}
                data-event-section={leadSection}
                style={{ '--height': `${height}%`, '--i': index }}
              />
            </span>
          )
        })}
      </div>

      <ul className="activity-list dashboard-card-scroll">
        {entries.map((entry) => (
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
