import { useState } from 'react'
import { Alert, Modal, ModalActions } from '../../components/ui'

/** Create or edit a milestone. Mount it only while open. */
export function MilestoneFormModal({ milestone, onSave, onClose }) {
  const isEditing = Boolean(milestone.id)
  const [title, setTitle] = useState(milestone.title ?? '')
  const [dueDate, setDueDate] = useState(milestone.dueDate ?? '')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  const submit = async (event) => {
    event.preventDefault()
    if (!title.trim()) return
    setSaving(true)
    setError('')
    try {
      await onSave({ id: milestone.id, title: title.trim(), dueDate })
      onClose()
    } catch (failure) {
      setError(failure.message)
      setSaving(false)
    }
  }

  return (
    <Modal
      isOpen
      onClose={onClose}
      className="todo-modal"
      subtitle={isEditing ? 'Edit milestone' : 'New milestone'}
      title={isEditing ? 'Update milestone' : 'What are you working towards?'}
    >
      <form className="todo-modal-form" onSubmit={submit} aria-busy={saving}>
        <label htmlFor="milestone-title">Milestone name</label>
        <input
          id="milestone-title"
          value={title}
          onChange={(event) => setTitle(event.target.value)}
          placeholder="e.g. Beta launch"
          maxLength={200}
          data-modal-initial-focus
          disabled={saving}
          required
        />
        <label htmlFor="milestone-date">Target date (optional)</label>
        <input
          id="milestone-date"
          type="date"
          value={dueDate}
          onChange={(event) => setDueDate(event.target.value)}
          disabled={saving}
        />
        {error && <Alert variant="error" onDismiss={() => setError('')}>{error}</Alert>}
        <ModalActions>
          <button className="secondary-button" type="button" onClick={onClose} disabled={saving}>Cancel</button>
          <button className="primary-button" type="submit" disabled={saving}>
            {saving ? 'Saving…' : isEditing ? 'Save changes' : 'Add milestone'}
          </button>
        </ModalActions>
      </form>
    </Modal>
  )
}
