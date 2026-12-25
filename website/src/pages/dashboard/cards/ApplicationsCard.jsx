import { applicationStops } from '../../../dashboard/cardData'

/** Compact horizontal pipeline bar + clickable stage count chips. */
export function ApplicationsCard({ jobs, unloaded, onOpen, onCreateJob }) {
  if (!jobs.length) {
    return (
      <div className="dashboard-widget-empty-row">
        <p className="dashboard-widget-empty">No applications yet.</p>
        {onCreateJob && (
          <button type="button" className="dashboard-empty-action" onClick={onCreateJob}>
            Add job
          </button>
        )}
      </div>
    )
  }

  const activeStops = applicationStops(jobs, unloaded).filter(({ count }) => count > 0)

  return (
    <div className="applications-card">
      <div className="pipeline-bar" aria-hidden="true">
        {activeStops.map(({ stage, count }, index) => (
          <span
            key={stage}
            data-stage={stage.toLowerCase()}
            style={{ '--count': count, '--i': index }}
          />
        ))}
      </div>
      <ul className="pipeline-stages dashboard-card-scroll">
        {activeStops.map(({ stage, items, count }) => (
          <li key={stage}>
            <button
              type="button"
              data-stage={stage.toLowerCase()}
              title={items.map((job) => job.company || job.role).join(', ')}
              onClick={onOpen}
            >
              <span className="pipeline-stage-dot" aria-hidden="true" />
              <span className="pipeline-stage-label">{stage}</span>
              <strong>{count}</strong>
            </button>
          </li>
        ))}
      </ul>
    </div>
  )
}
