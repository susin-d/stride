import { EVENT_SECTIONS, MINUTES_PER_DAY } from '../../../dashboard/cardData'

const SLOT_MINUTES = 15
const SLOTS = Array.from({ length: MINUTES_PER_DAY / SLOT_MINUTES }, (_, index) => index * SLOT_MINUTES)
const HOUR_LABELS = [0, 6, 12, 18, 24]
const MAX_LISTED = 3

const clockLabel = (minutes) =>
  new Date(2000, 0, 1, 0, minutes).toLocaleTimeString(undefined, { hour: 'numeric', minute: '2-digit' })

function describeSlot(slot, nowMinutes, events) {
  const end = slot + SLOT_MINUTES
  const event = events.find(({ minutes }) => minutes && minutes.from < end && minutes.to > slot)
  const isNow = nowMinutes >= slot && nowMinutes < end
  return {
    section: event && EVENT_SECTIONS[event.type],
    className: [event && 'is-busy', isNow && 'is-now', end <= nowMinutes && 'is-past'].filter(Boolean).join(' '),
  }
}

/** The day as a histogram of quarter hours: tall bars are booked, in the colour of what fills them. */
export function TodayCard({ events, now, onOpenEvent }) {
  const nowMinutes = now.getHours() * 60 + now.getMinutes()
  const left = MINUTES_PER_DAY - nowMinutes
  const ahead = events.filter(({ minutes }) => !minutes || minutes.to > nowMinutes)
  const listed = (ahead.length ? ahead : events).slice(0, MAX_LISTED)

  return (
    <div className="today-card">
      <p className="tile-figure">
        <strong>{Math.floor(left / 60)}<small>h</small> {left % 60}<small>m</small></strong>
        <span>left today</span>
      </p>
      <div className="today-bars" aria-hidden="true">
        {SLOTS.map((slot, index) => {
          const { section, className } = describeSlot(slot, nowMinutes, events)
          return <i key={slot} className={className} data-event-section={section} style={{ '--i': index }} />
        })}
      </div>
      <div className="today-hours" aria-hidden="true">
        {HOUR_LABELS.map((hour) => <span key={hour}>{hour}</span>)}
      </div>
      {listed.length === 0 ? (
        <p className="dashboard-widget-empty">Nothing booked. The rest of the day is yours.</p>
      ) : (
        <ul className="today-events">
          {listed.map((event) => (
            <li key={event.id}>
              <button type="button" onClick={() => onOpenEvent(event)}>
                <span>{event.minutes ? clockLabel(event.minutes.from) : 'Any time'}</span>
                <strong>{event.label}</strong>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
