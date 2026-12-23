import { Fragment } from 'react'
import { countdown } from '../../../dashboard/cardData'

const MAX_RINGS = 4
const CENTER = 100
const OUTER_RADIUS = 90
const RING_STEP = 14

const startLabel = (value) =>
  new Date(value).toLocaleString(undefined, { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' })

function Countdown({ parts }) {
  if (!parts) return 'Live'
  return parts.map(({ value, unit }, index) => (
    <Fragment key={unit}>{index > 0 && ' '}{value}<small>{unit}</small></Fragment>
  ))
}

/** Radial countdown: one ring per contest, shrinking as its start gets closer. */
export function ContestsCard({ contests, now, onOpen }) {
  if (!contests.length) return <p className="dashboard-widget-empty">No contests lined up. New ones show here as soon as they are listed.</p>

  const shown = contests.slice(0, MAX_RINGS)
  const waits = shown.map(({ startsAt }) => Math.max(0, new Date(startsAt) - now))
  const longest = Math.max(...waits, 1)

  return (
    <div className="contests-card">
      <div className="contest-dial">
        <svg viewBox="0 0 200 200" aria-hidden="true">
          {shown.map((contest, index) => {
            const radius = OUTER_RADIUS - (shown.length - 1 - index) * RING_STEP
            return (
              <g key={contest.id} style={{ '--i': index }}>
                <circle className="dial-track" cx={CENTER} cy={CENTER} r={radius} />
                <circle
                  className="dial-ring"
                  cx={CENTER}
                  cy={CENTER}
                  r={radius}
                  pathLength="100"
                  strokeDasharray={`${Math.max(4, (waits[index] / longest) * 82)} 100`}
                />
              </g>
            )
          })}
        </svg>
        <p><strong><Countdown parts={countdown(shown[0].startsAt, now)} /></strong></p>
      </div>
      <ul>
        {shown.map((contest, index) => (
          <li key={contest.id} style={{ '--i': index }}>
            <button type="button" onClick={onOpen}>
              <strong>{contest.name}</strong>
              <span>{contest.site}, {startLabel(contest.startsAt)}</span>
            </button>
          </li>
        ))}
      </ul>
    </div>
  )
}
