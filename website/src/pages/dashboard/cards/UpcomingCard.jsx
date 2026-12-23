import { useState } from 'react'
import { EVENT_SECTIONS, daysUntil } from '../../../dashboard/cardData'

const MAX_LISTED = 3
const MAX_BLOCKS = 6

const dayDate = (key) => new Date(`${key}T12:00:00`)
const relativeDay = (days) => (days === 0 ? 'Today' : days === 1 ? 'Tomorrow' : `In ${days} days`)

/** The next busy days as stacked columns, one block per event; picking a day lists it. */
export function UpcomingCard({ days, now, onOpenEvent }) {
  const [pickedKey, setPickedKey] = useState(null)
  if (!days.length) return <p className="dashboard-widget-empty">No dates ahead. Tasks and events with a date appear here.</p>

  const picked = days.find(({ key }) => key === pickedKey) ?? days[0]
  const pickedDate = dayDate(picked.key)
  const hiddenCount = picked.events.length - MAX_LISTED

  return (
    <div className="upcoming-card">
      <div className="day-columns" role="group" aria-label="Choose a day">
        {days.map(({ key, events }, index) => {
          const date = dayDate(key)
          return (
            <button
              key={key}
              type="button"
              aria-pressed={key === picked.key}
              aria-label={`${date.toLocaleDateString(undefined, { weekday: 'long', month: 'long', day: 'numeric' })}, ${events.length} ${events.length === 1 ? 'event' : 'events'}`}
              style={{ '--i': index }}
              onClick={() => setPickedKey(key)}
            >
              <span className="day-blocks">
                {events.slice(0, MAX_BLOCKS).map((event) => <i key={event.id} data-event-section={EVENT_SECTIONS[event.type]} />)}
              </span>
              <strong>{date.getDate()}</strong>
              <span>{date.toLocaleDateString(undefined, { weekday: 'short' })}</span>
            </button>
          )
        })}
      </div>
      <p className="upcoming-when">
        <strong>{relativeDay(daysUntil(pickedDate, now))}</strong>
        <span>{pickedDate.toLocaleDateString(undefined, { month: 'long', day: 'numeric' })}</span>
      </p>
      <ul className="upcoming-events">
        {picked.events.slice(0, MAX_LISTED).map((event) => (
          <li key={event.id} data-event-section={EVENT_SECTIONS[event.type]}>
            <button type="button" onClick={() => onOpenEvent(event)}>{event.label}</button>
          </li>
        ))}
        {hiddenCount > 0 && <li className="is-more">{hiddenCount} more that day</li>}
      </ul>
    </div>
  )
}
