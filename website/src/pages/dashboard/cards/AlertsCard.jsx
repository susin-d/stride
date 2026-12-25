/** Compact unread ratio bar + scrollable alert inbox list. */
export function AlertsCard({ notifications, onOpen }) {
  if (!notifications.length) {
    return (
      <div className="dashboard-widget-empty-row">
        <p className="dashboard-widget-empty">You are all caught up.</p>
      </div>
    )
  }

  const unread = notifications.filter((notification) => notification.unread)
  const ordered = [...unread, ...notifications.filter((notification) => !notification.unread)]
  const unreadShare = Math.round((unread.length / notifications.length) * 100)

  return (
    <div className="alerts-card">
      <div className="alerts-bar" aria-hidden="true">
        <span style={{ '--progress': `${unreadShare}%` }} />
      </div>
      <ul className="alerts-list dashboard-card-scroll">
        {ordered.map((alert, index) => (
          <li key={alert.id ?? `${alert.title}-${index}`} className={alert.unread ? 'is-unread' : ''}>
            <button type="button" onClick={onOpen}>
              <span className="alert-dot" aria-hidden="true" />
              <span className="alert-copy">
                <strong>{alert.title}</strong>
                {alert.message && <span>{alert.message}</span>}
              </span>
              {alert.time && <time>{alert.time}</time>}
            </button>
          </li>
        ))}
      </ul>
    </div>
  )
}
