import { useRef, useState } from 'react'
import { Alert } from './Alert'
import { feedbackMessages as messages } from './feedbackMessages'
import { formatMessage } from '../../lib/messages'

export function UndoAction({ title, onUndo, onDismiss }) {
  const pending = useRef(false)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  const restore = async () => {
    if (pending.current) return
    pending.current = true
    setSaving(true)
    setError('')
    try {
      await onUndo()
    } catch (failure) {
      setError(failure.message || formatMessage(messages.restoreError))
    } finally {
      pending.current = false
      setSaving(false)
    }
  }

  return (
    <Alert variant={error ? 'error' : 'success'} title={title} onDismiss={saving ? undefined : onDismiss}>
      {error && <p>{error}</p>}
      <button type="button" className="secondary-button" onClick={restore} disabled={saving} aria-busy={saving}>
        {formatMessage(saving ? messages.restoring : messages.undo)}
      </button>
    </Alert>
  )
}
