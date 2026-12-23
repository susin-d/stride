import { applicationStops } from '../../../dashboard/cardData'

const BASE_SIZE = 58
const SIZE_STEP = 24
const MAX_SIZE = 124

const bubbleSize = (count) => Math.min(MAX_SIZE, Math.round(BASE_SIZE + SIZE_STEP * Math.sqrt(count)))

/** Applications as packed bubbles: the more in a stage, the bigger its bubble. */
export function ApplicationsCard({ jobs, onOpen }) {
  if (!jobs.length) return <p className="dashboard-widget-empty">No applications yet. Save a job to start your pipeline.</p>
  return (
    <ul className="bubbles">
      {applicationStops(jobs).filter(({ items }) => items.length).map(({ stage, items }, index) => (
        <li key={stage}>
          <button
            type="button"
            data-stage={stage.toLowerCase()}
            style={{ '--size': `${bubbleSize(items.length)}px`, '--i': index }}
            title={items.map((job) => job.company || job.role).join(', ')}
            onClick={onOpen}
          >
            <strong>{items.length}</strong>
            <span>{stage}</span>
          </button>
        </li>
      ))}
    </ul>
  )
}
