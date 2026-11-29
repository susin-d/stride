import { AlertTriangle, Check, Inbox, RefreshCw, X } from 'lucide-react'
import { EmptyState } from '../../components/ui'

export function IntakeTriagePanel({
  items,
  syncing,
  onSyncAll,
  onApprove,
  onDismiss,
}) {
  return (
    <section className="sched-triage" aria-label="AI Triage Inbox">
      <div className="sched-queue-head">
        <div>
          <h2>AI Triage Inbox</h2>
          <p>{(items || []).length} pending from connected sources</p>
        </div>
        <button
          type="button"
          className="secondary-button sched-btn-compact"
          onClick={onSyncAll}
          disabled={syncing}
        >
          <RefreshCw size={13} />
          <span>{syncing ? 'Scanning…' : 'Scan sources'}</span>
        </button>
      </div>

      {!items?.length ? (
        <EmptyState
          icon={Inbox}
          title="Triage queue clear"
          description="Incoming items from Gmail, WhatsApp, Chats, Calls, or Quick Drop appear here."
        />
      ) : (
        <ul className="sched-queue-list">
          {items.map((item) => (
            <li key={item.id} className="sched-triage-item">
              <div className="sched-triage-meta">
                <span className="sched-pill">{item.source}</span>
                <span className="sched-pill">{item.proposed_kind}</span>
                <span className="sched-triage-conf">{Math.round((item.confidence || 0.8) * 100)}%</span>
              </div>
              <strong>{item.title}</strong>
              {item.source_label && <small className="sched-triage-src">{item.source_label}</small>}
              {item.conflict_summary?.length > 0 && (
                <div className="sched-triage-conflict">
                  <AlertTriangle size={12} />
                  <span>Conflicts with {item.conflict_summary.join(', ')}</span>
                </div>
              )}
              <div className="sched-triage-actions">
                <button
                  type="button"
                  className="primary-button sched-btn-compact"
                  onClick={() => onApprove(item)}
                >
                  <Check size={13} />
                  <span>Approve</span>
                </button>
                <button
                  type="button"
                  className="secondary-button sched-btn-compact"
                  onClick={() => onDismiss(item.id)}
                >
                  <X size={13} />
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
