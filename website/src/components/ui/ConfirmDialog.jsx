import { useRef, useState } from 'react'
import { Alert } from './Alert'
import { Modal } from './Modal'
import { feedbackMessages as messages } from './feedbackMessages'
import { formatMessage } from '../../lib/messages'

export function ConfirmDialog({
  isOpen,
  title = formatMessage(messages.confirmTitle),
  message,
  confirmLabel = formatMessage(messages.confirm),
  destructive = true,
  onConfirm,
  onCancel,
}) {
  if (!isOpen) return null
  return <ConfirmDialogContent {...{ title, message, confirmLabel, destructive, onConfirm, onCancel }} />
}

function ConfirmDialogContent({ title, message, confirmLabel, destructive, onConfirm, onCancel }) {
  const pending = useRef(false)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const confirm = async () => {
    if (pending.current) return
    pending.current = true
    setSaving(true)
    setError('')
    try {
      await onConfirm()
    } catch (failure) {
      setError(failure?.message || formatMessage(messages.actionError))
    } finally {
      pending.current = false
      setSaving(false)
    }
  }

  return (
    <Modal
      isOpen
      onClose={saving ? null : onCancel}
      title={title}
      backdropClassName="confirm-dialog-backdrop"
    >
      <p>{message}</p>
      {error && <Alert variant="error">{error}</Alert>}
      {saving && <Alert>{formatMessage(messages.applying)}</Alert>}
      <div className="modal-actions" aria-busy={saving}>
        <button type="button" className="secondary-button" onClick={onCancel} disabled={saving} data-modal-initial-focus>{formatMessage(messages.cancel)}</button>
        <button
          type="button"
          className={destructive ? 'danger-button' : 'primary-button'}
          onClick={confirm}
          disabled={saving}
        >
          {confirmLabel}
        </button>
      </div>
    </Modal>
  )
}
