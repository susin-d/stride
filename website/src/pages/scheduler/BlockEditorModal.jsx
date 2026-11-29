import { useEffect, useState } from 'react'
import { Trash2 } from 'lucide-react'
import { CustomDropdown, Modal } from '../../components/ui'

function toLocalInput(iso) {
  if (!iso) return ''
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return ''
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`
}

export function BlockEditorModal({ isOpen, initialBlock, onClose, onSave, onDelete }) {
  const [title, setTitle] = useState('')
  const [blockType, setBlockType] = useState('event')
  const [startLocal, setStartLocal] = useState('')
  const [endLocal, setEndLocal] = useState('')
  const [recurrenceRule, setRecurrenceRule] = useState('')
  const [description, setDescription] = useState('')
  const [locked, setLocked] = useState(false)
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    if (!isOpen) return
    setTitle(initialBlock?.title || '')
    setBlockType(initialBlock?.block_type || 'event')
    setStartLocal(toLocalInput(initialBlock?.start_at))
    setEndLocal(toLocalInput(initialBlock?.end_at))
    setRecurrenceRule(initialBlock?.recurrence_rule || '')
    setDescription(initialBlock?.description || '')
    setLocked(Boolean(initialBlock?.locked))
  }, [isOpen, initialBlock])

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (!title.trim() || !startLocal || !endLocal || saving) return
    setSaving(true)
    try {
      await onSave({
        title: title.trim(),
        block_type: blockType,
        start_at: new Date(startLocal).toISOString(),
        end_at: new Date(endLocal).toISOString(),
        recurrence_rule: recurrenceRule || null,
        description: description.trim(),
        locked,
      })
      onClose()
    } finally {
      setSaving(false)
    }
  }

  const targetId = initialBlock?.base_block_id || initialBlock?.id

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      subtitle={targetId ? 'Edit block' : 'New timetable block'}
      title={targetId ? 'Update time block' : 'Schedule time block'}
    >
      <form className="sched-modal-form" onSubmit={handleSubmit}>
        <label className="input-label">Title</label>
        <input
          className="form-input"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          placeholder="e.g. Algorithms Lecture or Deep Work"
          data-modal-initial-focus
          required
        />

        <div className="sched-modal-row">
          <div>
            <label className="input-label">Type</label>
            <CustomDropdown
              value={blockType}
              onChange={setBlockType}
              ariaLabel="Block type"
              options={[
                { value: 'event', label: 'Event / Meeting' },
                { value: 'routine', label: 'Routine / Class' },
                { value: 'focus', label: 'Deep Focus' },
                { value: 'task', label: 'Task Slot' },
              ]}
            />
          </div>
          <div>
            <label className="input-label">Repeat</label>
            <CustomDropdown
              value={recurrenceRule}
              onChange={setRecurrenceRule}
              ariaLabel="Recurrence"
              options={[
                { value: '', label: 'Does not repeat' },
                { value: 'DAILY', label: 'Every day' },
                { value: 'WEEKDAYS', label: 'Weekdays (Mon–Fri)' },
                { value: 'WEEKLY:MO,WE,FR', label: 'Mon / Wed / Fri' },
                { value: 'WEEKLY:TU,TH', label: 'Tue / Thu' },
              ]}
            />
          </div>
        </div>

        <div className="sched-modal-row">
          <div>
            <label className="input-label">Starts</label>
            <input
              type="datetime-local"
              className="form-input"
              value={startLocal}
              onChange={(e) => setStartLocal(e.target.value)}
              required
            />
          </div>
          <div>
            <label className="input-label">Ends</label>
            <input
              type="datetime-local"
              className="form-input"
              value={endLocal}
              onChange={(e) => setEndLocal(e.target.value)}
              required
            />
          </div>
        </div>

        <label className="input-label">Notes</label>
        <textarea
          className="form-input"
          rows={2}
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          placeholder="Optional location, link, or agenda"
        />

        <label className="sched-checkbox-row">
          <input type="checkbox" checked={locked} onChange={(e) => setLocked(e.target.checked)} />
          <span>Lock this block (AI auto-rebalance will never move it)</span>
        </label>

        <div className="sched-modal-actions">
          {targetId && (
            <button
              type="button"
              className="secondary-button"
              onClick={async () => {
                await onDelete(targetId)
                onClose()
              }}
            >
              <Trash2 size={14} /> Delete
            </button>
          )}
          <div className="sched-modal-actions-right">
            <button type="button" className="secondary-button" onClick={onClose}>
              Cancel
            </button>
            <button type="submit" className="primary-button" disabled={saving}>
              {saving ? 'Saving…' : 'Save block'}
            </button>
          </div>
        </div>
      </form>
    </Modal>
  )
}
