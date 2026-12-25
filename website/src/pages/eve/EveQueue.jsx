import { Pencil, Play, X } from 'lucide-react'

/** Messages that are sent once Eve has finished her current reply. */
export function EveQueue({ queue, isPaused, isBusy, onResume, onRemove, onEdit }) {
  if (!queue.length) return null
  return (
    <section className="eve-queued-panel" aria-label="Waiting messages">
      <div className="eve-queued-header">
        <span className="eve-queued-title">{queue.length === 1 ? '1 message waiting' : `${queue.length} messages waiting`}</span>
        {isPaused && !isBusy ? (
          <button type="button" className="eve-queue-pill-btn primary" onClick={onResume}>
            <Play size={12} aria-hidden="true" /> Send now
          </button>
        ) : (
          <span className="eve-queued-hint">Sent after this reply</span>
        )}
      </div>
      <ul className="eve-queued-list">
        {queue.map((item) => (
          <li className="eve-queued-item-row" key={item.id}>
            <span className="eve-queued-item-text">{item.content || item.skill?.name || item.attachments.map(({ name }) => name).join(', ')}</span>
            <span className="eve-queued-item-actions">
              {!item.attachments.length && !item.skill && (
                <button type="button" className="eve-queued-action-btn" onClick={() => onEdit(item)} aria-label="Edit waiting message">
                  <Pencil size={13} />
                </button>
              )}
              <button type="button" className="eve-queued-action-btn delete" onClick={() => onRemove(item.id)} aria-label="Remove waiting message">
                <X size={13} />
              </button>
            </span>
          </li>
        ))}
      </ul>
    </section>
  )
}
