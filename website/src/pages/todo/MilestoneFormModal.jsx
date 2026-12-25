import { useState } from 'react'
import { LinkedRecords } from '../../components/links/LinkedRecords'
import { Alert, CustomDropdown, Modal, ModalActions } from '../../components/ui'
import { milestoneProgressType, PERCENT_TARGET, PERCENT_UNIT } from './taskUtils'

const PROGRESS_OPTIONS = [
  { value: 'tasks', label: 'Tasks completed' },
  { value: 'number', label: 'Number (300/900)' },
  { value: 'percent', label: 'Percentage (24/100%)' },
]

/** Create or edit a milestone. Mount it only while open. */
export function MilestoneFormModal({ milestone, onSave, onClose }) {
  const isEditing = Boolean(milestone.id)
  const [title, setTitle] = useState(milestone.title ?? '')
  const [dueDate, setDueDate] = useState(milestone.dueDate ?? '')
  const initialType = milestoneProgressType(milestone)
  const [progressType, setProgressType] = useState(initialType)
  const [current, setCurrent] = useState(String(milestone.progressCurrent ?? 0))
  const [target, setTarget] = useState(initialType === 'number' ? String(milestone.progressTarget) : '')
  const [unit, setUnit] = useState(initialType === 'number' ? milestone.progressUnit : '')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  const submit = async (event) => {
    event.preventDefault()
    if (!title.trim()) return
    setSaving(true)
    setError('')
    try {
      await onSave({
        id: milestone.id,
        title: title.trim(),
        dueDate,
        progressCurrent: Number(current),
        progressTarget: { tasks: null, number: Number(target), percent: PERCENT_TARGET }[progressType],
        progressUnit: { tasks: '', number: unit.trim(), percent: PERCENT_UNIT }[progressType],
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
        <label htmlFor="milestone-progress-type">Measure progress by</label>
        <CustomDropdown
          id="milestone-progress-type"
          value={progressType}
          onChange={setProgressType}
          options={PROGRESS_OPTIONS}
          disabled={saving}
        />
        {progressType !== 'tasks' && (
          <div className="todo-form-grid">
            <div className="todo-form-cell">
              <label htmlFor="milestone-current">{progressType === 'percent' ? 'Done so far (%)' : 'Done so far'}</label>
              <input
                id="milestone-current"
                type="number"
                min="0"
                max={progressType === 'percent' ? PERCENT_TARGET : undefined}
                step="any"
                value={current}
                onChange={(event) => setCurrent(event.target.value)}
                disabled={saving}
                required
              />
            </div>
            {progressType === 'number' && (
              <div className="todo-form-cell">
                <label htmlFor="milestone-target">Goal</label>
                <input
                  id="milestone-target"
                  type="number"
                  min="0.01"
                  step="any"
                  value={target}
                  onChange={(event) => setTarget(event.target.value)}
                  placeholder="900"
                  disabled={saving}
                  required
                />
              </div>
            )}
          </div>
        )}
        {progressType === 'number' && (
          <>
            <label htmlFor="milestone-unit">Unit (optional)</label>
            <input
              id="milestone-unit"
              value={unit}
              onChange={(event) => setUnit(event.target.value)}
              placeholder="e.g. problems"
              maxLength={24}
              disabled={saving}
            />
          </>
        )}
        {error && <Alert variant="error" onDismiss={() => setError('')}>{error}</Alert>}
        <ModalActions>
          <button className="secondary-button" type="button" onClick={onClose} disabled={saving}>Cancel</button>
          <button className="primary-button" type="submit" disabled={saving}>
            {saving ? 'Saving…' : isEditing ? 'Save changes' : 'Add milestone'}
          </button>
        </ModalActions>
      </form>
      {isEditing && <LinkedRecords kind="milestones" recordId={milestone.id} />}
    </Modal>
  )
}
