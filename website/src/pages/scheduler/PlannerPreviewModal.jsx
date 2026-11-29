import { Check, Clock3 } from 'lucide-react'
import { Modal } from '../../components/ui'

export function PlannerPreviewModal({ isOpen, preview, onClose, onApply, applying }) {
  const planned = preview?.planned || []
  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      subtitle="AI Schedule Proposal"
      title="Review proposed time slots"
    >
      <div className="sched-preview-body">
        <p className="sched-preview-summary">{preview?.summary}</p>
        {planned.length > 0 && (
          <ul className="sched-preview-list">
            {planned.map((slot) => (
              <li key={slot.todo_id} className="sched-preview-item">
                <div>
                  <strong>{slot.title}</strong>
                  <small>{slot.reason}</small>
                </div>
                <span className="sched-preview-time">
                  <Clock3 size={12} />
                  {new Date(slot.start_at).toLocaleString(undefined, {
                    weekday: 'short',
                    hour: '2-digit',
                    minute: '2-digit',
                  })}
                  {' · '}
                  {slot.duration_minutes}m
                </span>
              </li>
            ))}
          </ul>
        )}
        <div className="sched-modal-actions">
          <div className="sched-modal-actions-right">
            <button type="button" className="secondary-button" onClick={onClose} disabled={applying}>
              Cancel
            </button>
            <button
              type="button"
              className="primary-button"
              onClick={onApply}
              disabled={applying || planned.length === 0}
            >
              <Check size={14} />
              <span>{applying ? 'Applying…' : `Apply ${planned.length} slot(s)`}</span>
            </button>
          </div>
        </div>
      </div>
    </Modal>
  )
}
