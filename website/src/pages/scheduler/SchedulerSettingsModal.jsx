import { useEffect, useMemo, useState } from 'react'
import { CustomDropdown, Modal } from '../../components/ui'
import { browserTimezone, timezoneOptions } from '../../utils/timezones'

export function SchedulerSettingsModal({ isOpen, preferences, onClose, onSave }) {
  const [workStart, setWorkStart] = useState('09:00')
  const [workEnd, setWorkEnd] = useState('18:00')
  const [focusWindow, setFocusWindow] = useState('morning')
  const [bufferMinutes, setBufferMinutes] = useState('10')
  const [scheduleWeekends, setScheduleWeekends] = useState(false)
  const [timezone, setTimezone] = useState(browserTimezone)
  const [saving, setSaving] = useState(false)
  const timezones = useMemo(() => timezoneOptions(timezone), [timezone])

  useEffect(() => {
    if (!isOpen || !preferences) return
    setWorkStart(preferences.work_start || '09:00')
    setWorkEnd(preferences.work_end || '18:00')
    setFocusWindow(preferences.focus_window || 'morning')
    setBufferMinutes(String(preferences.buffer_minutes ?? 10))
    setScheduleWeekends(Boolean(preferences.schedule_weekends))
    setTimezone(preferences.timezone || browserTimezone())
  }, [isOpen, preferences])

  const handleSubmit = async (e) => {
    e.preventDefault()
    setSaving(true)
    try {
      await onSave({
        ...(preferences || {}),
        work_start: workStart,
        work_end: workEnd,
        focus_window: focusWindow,
        buffer_minutes: Number(bufferMinutes) || 0,
        schedule_weekends: scheduleWeekends,
        timezone,
      })
      onClose()
    } finally {
      setSaving(false)
    }
  }

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      subtitle="AI Planner Preferences"
      title="Working hours & buffers"
    >
      <form className="sched-modal-form" onSubmit={handleSubmit}>
        <div className="sched-modal-row">
          <div>
            <label className="input-label">Day starts</label>
            <input
              type="time"
              className="form-input"
              value={workStart}
              onChange={(e) => setWorkStart(e.target.value)}
              required
            />
          </div>
          <div>
            <label className="input-label">Day ends</label>
            <input
              type="time"
              className="form-input"
              value={workEnd}
              onChange={(e) => setWorkEnd(e.target.value)}
              required
            />
          </div>
        </div>

        <div className="sched-modal-row">
          <div>
            <label className="input-label">Deep focus window</label>
            <CustomDropdown
              value={focusWindow}
              onChange={setFocusWindow}
              ariaLabel="Focus window"
              options={[
                { value: 'morning', label: 'Morning' },
                { value: 'afternoon', label: 'Afternoon' },
                { value: 'evening', label: 'Evening' },
              ]}
            />
          </div>
          <div>
            <label className="input-label">Buffer between blocks</label>
            <CustomDropdown
              value={bufferMinutes}
              onChange={setBufferMinutes}
              ariaLabel="Buffer minutes"
              options={[
                { value: '0', label: 'None' },
                { value: '5', label: '5 minutes' },
                { value: '10', label: '10 minutes' },
                { value: '15', label: '15 minutes' },
                { value: '30', label: '30 minutes' },
              ]}
            />
          </div>
        </div>

        <div>
          <label className="input-label" htmlFor="scheduler-timezone">Time zone of these hours</label>
          <select
            id="scheduler-timezone"
            className="form-input"
            value={timezone}
            onChange={(e) => setTimezone(e.target.value)}
          >
            {timezones.map((name) => <option key={name} value={name}>{name.replaceAll('_', ' ')}</option>)}
          </select>
        </div>

        <label className="sched-checkbox-row">
          <input
            type="checkbox"
            checked={scheduleWeekends}
            onChange={(e) => setScheduleWeekends(e.target.checked)}
          />
          <span>Allow AI auto-planner to schedule tasks on weekends</span>
        </label>

        <div className="sched-modal-actions">
          <div className="sched-modal-actions-right">
            <button type="button" className="secondary-button" onClick={onClose}>
              Cancel
            </button>
            <button type="submit" className="primary-button" disabled={saving}>
              {saving ? 'Saving…' : 'Save preferences'}
            </button>
          </div>
        </div>
      </form>
    </Modal>
  )
}
