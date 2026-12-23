import { useState } from 'react'
import { ChevronLeft, ChevronRight } from 'lucide-react'

const TICKS = Array.from({ length: 41 }, (_, index) => index)
const CENTER = { x: 120, y: 118 }

/** Half gauge of ticks for the unread share, with one alert at a time below. */
export function AlertsCard({ notifications, onOpen }) {
  const [position, setPosition] = useState(0)
  if (!notifications.length) return <p className="dashboard-widget-empty">You are all caught up.</p>

  const unread = notifications.filter((notification) => notification.unread)
  const alerts = [...unread, ...notifications.filter((notification) => !notification.unread)]
  const index = Math.min(position, alerts.length - 1)
  const alert = alerts[index]
  const litTicks = Math.round((unread.length / alerts.length) * TICKS.length)

  return (
    <div className="alerts-card">
      <div className="gauge">
        <svg viewBox="0 0 240 124" aria-hidden="true">
          {TICKS.map((tick) => (
            <line
              key={tick}
              className={tick < litTicks ? 'is-lit' : ''}
              style={{ '--i': tick }}
              x1={CENTER.x - 110}
              x2={CENTER.x - 84}
              y1={CENTER.y}
              y2={CENTER.y}
              transform={`rotate(${(tick / (TICKS.length - 1)) * 180} ${CENTER.x} ${CENTER.y})`}
            />
          ))}
        </svg>
        <p><strong>{unread.length}</strong><span>of {alerts.length} unread</span></p>
      </div>
      <button type="button" className="alert-lead" onClick={onOpen}>
        <strong>{alert.title}</strong>
        <span>{[alert.message, alert.time].filter(Boolean).join(' · ')}</span>
      </button>
      {alerts.length > 1 && (
        <div className="alert-pager">
          <button type="button" aria-label="Previous alert" disabled={index === 0} onClick={() => setPosition(index - 1)}>
            <ChevronLeft size={18} aria-hidden="true" />
          </button>
          <span aria-live="polite">{index + 1} of {alerts.length}</span>
          <button type="button" aria-label="Next alert" disabled={index === alerts.length - 1} onClick={() => setPosition(index + 1)}>
            <ChevronRight size={18} aria-hidden="true" />
          </button>
        </div>
      )}
    </div>
  )
}
