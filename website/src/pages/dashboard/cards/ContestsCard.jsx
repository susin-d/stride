import { Fragment } from 'react'
import { countdown } from '../../../dashboard/cardData'

const startLabel = (value) =>
  new Date(value).toLocaleString(undefined, { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' })

function Countdown({ parts }) {
  if (!parts) return 'Live'
  return parts.map(({ value, unit }, index) => (
    <Fragment key={unit}>{index > 0 && ' '}{value}<small>{unit}</small></Fragment>
  ))
}

/** Compact "Next up" countdown banner + scrollable list of upcoming contests. */
export function ContestsCard({ contests, now, onOpen }) {
  if (!contests.length) {
    return (
      <div className="dashboard-widget-empty-row">
        <p className="dashboard-widget-empty">No contests lined up.</p>
        <button type="button" className="dashboard-empty-action" onClick={onOpen}>
          Browse contests
        </button>
      </div>
    )
  }

  const [next, ...rest] = contests
  const nextParts = countdown(next.startsAt, now)

  return (
    <div className="contests-card">
      <button type="button" className="contest-next-banner" onClick={onOpen}>
        <span className={`contest-countdown-pill ${nextParts ? '' : 'is-live'}`}>
          <Countdown parts={nextParts} />
        </span>
        <span className="contest-next-info">
          <strong>{next.name}</strong>
          <span>{next.site} · {startLabel(next.startsAt)}</span>
        </span>
      </button>

      {rest.length > 0 && (
        <ul className="contest-list dashboard-card-scroll">
          {rest.map((contest) => (
            <li key={contest.id}>
              <button type="button" onClick={onOpen}>
                <strong>{contest.name}</strong>
                <span>{contest.site} · {startLabel(contest.startsAt)}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
