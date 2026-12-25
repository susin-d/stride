import { useState } from 'react'
import { EVENT_SECTIONS, daysUntil } from '../../../dashboard/cardData'

const MAX_DOTS = 4

const dayDate = (key) => new Date(`${key}T12:00:00`)
const relativeDay = (days) => (days === 0 ? 'Today' : days === 1 ? 'Tomorrow' : `In ${days}d`)

/** Compact 7-day horizontal chip strip + scrollable events for the selected day. */
export function UpcomingCard({ days, now, onOpenEvent, onOpenCalendar }) {
  const [pickedKey, setPickedKey] = useState(null)

  if (!days.length) {
    return (
      <div className="dashboard-widget-empty-row">
        <p className="dashboard-widget-empty">No upcoming dates.</p>
        {onOpenCalendar && (
          <button type="button" className="dashboard-empty-action" onClick={onOpenCalendar}>
            Open calendar
          </button>
        )}
      </div>
    )
  }

  const picked = days.find(({ key }) => key === pickedKey) ?? days[0]
  const pickedDate = dayDate(picked.key)

  return (
    <div className="upcoming-card">
      <div className="day-strip" role="group" aria-label="Choose a day">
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
              <span className="day-strip-wd">{date.toLocaleDateString(undefined, { weekday: 'short' })}</span>
              <strong>{date.getDate()}</strong>
              <span className="day-strip-dots" aria-hidden="true">
                {events.slice(0, MAX_DOTS).map((event) => (
                  <i key={event.id} data-event-section={EVENT_SECTIONS[event.type]} />
                ))}
              </span>
            </button>
          )
        })}
      </div>

      <p className="upcoming-when">
        <strong>{relativeDay(daysUntil(pickedDate, now))}</strong>
        <span>{pickedDate.toLocaleDateString(undefined, { month: 'short', day: 'numeric' })}</span>
      </p>

      <ul className="upcoming-events dashboard-card-scroll">
        {picked.events.map((event) => (
          <li key={event.id} data-event-section={EVENT_SECTIONS[event.type]}>
            <button type="button" onClick={() => onOpenEvent(event)}>
              <span>{event.label}</span>
            </button>
          </li>
        ))}
      </ul>
    </div>
  )
}
