import { AlertTriangle, Check, Inbox, RefreshCw, X } from 'lucide-react'

export function IntakeTriagePanel({
  items,
  syncing,
  onSyncAll,
  onApprove,
  onDismiss,
}) {
  const count = (items || []).length

  return (
    <section className="sched-pane" aria-label="AI Triage Inbox">
      <div className="sched-pane-bar">
        <span className="sched-pane-meta">
          {count === 0 ? 'No pending items' : `${count} pending`}
        </span>
        <button
          type="button"
          className="sched-ghost-btn"
          onClick={onSyncAll}
          disabled={syncing}
        >
          <RefreshCw size={13} className={syncing ? 'sched-spin' : ''} aria-hidden="true" />
          <span>{syncing ? 'Scanning…' : 'Scan sources'}</span>
        </button>
      </div>

      {!items?.length ? (
        <div className="sched-quiet-empty">
          <Inbox size={18} className="sched-quiet-empty-icon" aria-hidden="true" />
          <p className="sched-quiet-empty-title">Triage queue clear</p>
          <p className="sched-quiet-empty-desc">
            Items from Gmail, WhatsApp, Chats, Calls, or Quick Drop appear here.
          </p>
        </div>
      ) : (
        <ul className="sched-list">
          {items.map((item) => (
            <li key={item.id} className="sched-triage-row">
              <div className="sched-triage-meta">
                <span className="sched-tag">{item.source}</span>
                <span className="sched-tag">{item.proposed_kind}</span>
                <span className="sched-triage-conf">
                  {Math.round((item.confidence || 0.8) * 100)}%
                </span>
              </div>
              <strong className="sched-row-title">{item.title}</strong>
              {item.source_label && <small className="sched-triage-src">{item.source_label}</small>}
              {item.conflict_summary?.length > 0 && (
                <div className="sched-triage-conflict">
                  <AlertTriangle size={12} aria-hidden="true" />
                  <span>Conflicts with {item.conflict_summary.join(', ')}</span>
                </div>
              )}
              <div className="sched-triage-actions">
                <button
                  type="button"
                  className="primary-button sched-btn-xs"
                  onClick={() => onApprove(item)}
                >
                  <Check size={12} aria-hidden="true" />
                  <span>Approve</span>
                </button>
                <button
                  type="button"
                  className="sched-ghost-btn"
                  onClick={() => onDismiss(item.id)}
                >
                  <X size={12} aria-hidden="true" />
                  <span>Dismiss</span>
                </button>
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
