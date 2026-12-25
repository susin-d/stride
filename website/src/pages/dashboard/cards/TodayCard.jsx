import { EVENT_SECTIONS, MINUTES_PER_DAY } from '../../../dashboard/cardData'

const SLOT_MINUTES = 15
const SLOTS = Array.from({ length: MINUTES_PER_DAY / SLOT_MINUTES }, (_, index) => index * SLOT_MINUTES)
const HOUR_LABELS = [0, 6, 12, 18, 24]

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

/** Compact quarter-hour day strip + quietly scrollable list of today's events. */
export function TodayCard({ events, now, onOpenEvent, onOpenCalendar }) {
  const nowMinutes = now.getHours() * 60 + now.getMinutes()
  const ahead = events.filter(({ minutes }) => !minutes || minutes.to > nowMinutes)
  const ordered = ahead.length ? [...ahead, ...events.filter((e) => !ahead.includes(e))] : events

  return (
    <div className="today-card">
      <div className="today-strip">
        <div className="today-bars" aria-hidden="true">
          {SLOTS.map((slot, index) => {
            const { section, className } = describeSlot(slot, nowMinutes, events)
            return <i key={slot} className={className} data-event-section={section} style={{ '--i': index }} />
          })}
        </div>
        <div className="today-hours" aria-hidden="true">
          {HOUR_LABELS.map((hour) => <span key={hour}>{hour}:00</span>)}
        </div>
      </div>

      {ordered.length === 0 ? (
        <div className="dashboard-widget-empty-row">
          <p className="dashboard-widget-empty">Nothing booked today.</p>
          {onOpenCalendar && (
            <button type="button" className="dashboard-empty-action" onClick={onOpenCalendar}>
              Open calendar
            </button>
          )}
        </div>
      ) : (
        <ul className="today-events dashboard-card-scroll">
          {ordered.map((event) => {
            const isPast = Boolean(event.minutes && event.minutes.to <= nowMinutes)
            return (
              <li key={event.id} className={isPast ? 'is-past' : ''} data-event-section={EVENT_SECTIONS[event.type]}>
                <button type="button" onClick={() => onOpenEvent(event)}>
                  <span className="today-event-dot" aria-hidden="true" />
                  <span className="today-event-time">
                    {event.minutes ? clockLabel(event.minutes.from) : 'Any time'}
                  </span>
                  <strong>{event.label}</strong>
                </button>
              </li>
            )
          })}
        </ul>
      )}
    </div>
  )
}
