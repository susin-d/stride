import { useState } from 'react'
import { LinkedRecords } from '../../components/links/LinkedRecords'
import { Alert, CustomDropdown, Modal, ModalActions } from '../../components/ui'
import { TASK_STATUSES } from './taskUtils'

const PRIORITY_OPTIONS = [
  { value: 'urgent', label: 'Urgent' },
  { value: 'high', label: 'High' },
  { value: 'medium', label: 'Medium' },
  { value: 'low', label: 'Low' },
]
const DURATION_OPTIONS = [
  { value: '15', label: '15 min' },
  { value: '30', label: '30 min' },
  { value: '45', label: '45 min' },
  { value: '60', label: '1 hour' },
  { value: '90', label: '1.5 hours' },
  { value: '120', label: '2 hours' },
]
/** Create or edit a task. Mount it only while open; `task` holds the starting values. */
export function TaskFormModal({ task, milestones, columns = TASK_STATUSES, onSave, onClose }) {
  const isEditing = Boolean(task.id)
  const [title, setTitle] = useState(task.title ?? '')
  const [dueDate, setDueDate] = useState(task.dueDate ?? '')
  const [priority, setPriority] = useState(task.priority ?? 'medium')
  const [duration, setDuration] = useState(String(task.durationMinutes ?? 30))
  const [status, setStatus] = useState(task.status ?? 'todo')
  const statusOptions = columns.some(({ id }) => id === status)
    ? columns.map(({ id, label }) => ({ value: id, label }))
    : [...columns.map(({ id, label }) => ({ value: id, label })), { value: status, label: status }]
  const [milestoneId, setMilestoneId] = useState(
    milestones.some((item) => item.id === task.milestoneId) ? task.milestoneId : '',
  )
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  // Eve and imports can store lengths outside the presets; keep them selectable
  const durationOptions = DURATION_OPTIONS.some((option) => option.value === duration)
    ? DURATION_OPTIONS
    : [{ value: duration, label: `${duration} min` }, ...DURATION_OPTIONS]

  const submit = async (event) => {
    event.preventDefault()
    if (!title.trim()) return
    setSaving(true)
    setError('')
    try {
      await onSave({
        id: task.id,
        title: title.trim(),
        dueDate,
        priority,
        durationMinutes: Number(duration),
        status,
        milestoneId: milestoneId || null,
      })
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
      subtitle={isEditing ? 'Edit task' : 'New task'}
      title={isEditing ? 'Update details' : 'What needs to be done?'}
    >
      <form className="todo-modal-form" onSubmit={submit} aria-busy={saving}>
        <label htmlFor="task-title">Task name</label>
        <input
          id="task-title"
          value={title}
          onChange={(event) => setTitle(event.target.value)}
          placeholder="Enter a task"
          maxLength={300}
          data-modal-initial-focus
          disabled={saving}
          required
        />
        <div className="todo-form-grid">
          <div className="todo-form-cell">
            <label htmlFor="task-date">Due date (optional)</label>
            <input
              id="task-date"
              type="date"
              value={dueDate}
              onChange={(event) => setDueDate(event.target.value)}
              disabled={saving}
            />
          </div>
          <div className="todo-form-cell">
            <label htmlFor="task-status">Status</label>
            <CustomDropdown id="task-status" value={status} onChange={setStatus} options={statusOptions} disabled={saving} />
          </div>
          <div className="todo-form-cell">
            <label htmlFor="task-priority">Priority</label>
            <CustomDropdown id="task-priority" value={priority} onChange={setPriority} options={PRIORITY_OPTIONS} disabled={saving} />
          </div>
          <div className="todo-form-cell">
            <label htmlFor="task-duration">Duration</label>
            <CustomDropdown id="task-duration" value={duration} onChange={setDuration} options={durationOptions} disabled={saving} />
          </div>
        </div>
        {milestones.length > 0 && (
          <>
            <label htmlFor="task-milestone">Milestone</label>
            <CustomDropdown
              id="task-milestone"
              value={milestoneId}
              onChange={setMilestoneId}
              options={[
                { value: '', label: 'No milestone' },
                ...milestones.map((item) => ({ value: item.id, label: item.title })),
              ]}
              disabled={saving}
            />
          </>
        )}
        {error && <Alert variant="error" onDismiss={() => setError('')}>{error}</Alert>}
        <ModalActions>
          <button className="secondary-button" type="button" onClick={onClose} disabled={saving}>Cancel</button>
          <button className="primary-button" type="submit" disabled={saving}>
            {saving ? 'Saving…' : isEditing ? 'Save changes' : 'Add task'}
          </button>
        </ModalActions>
      </form>
      {isEditing && <LinkedRecords kind="todos" recordId={task.id} />}
    </Modal>
  )
}
