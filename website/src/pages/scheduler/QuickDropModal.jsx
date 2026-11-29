import { useRef, useState } from 'react'
import { FileUp, Sparkles } from 'lucide-react'
import { Alert, Modal } from '../../components/ui'

export function QuickDropModal({ isOpen, onClose, onSubmitText, onSubmitFile }) {
  const [text, setText] = useState('')
  const [autoApply, setAutoApply] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')
  const fileRef = useRef(null)

  const handleTextSubmit = async (e) => {
    e.preventDefault()
    if (!text.trim() || submitting) return
    setSubmitting(true)
    setError('')
    try {
      await onSubmitText(text.trim(), autoApply)
      setText('')
      onClose()
    } catch (err) {
      setError(err.message || 'Could not extract schedule items.')
    } finally {
      setSubmitting(false)
    }
  }

  const handleFileChange = async (e) => {
    const file = e.target.files?.[0]
    if (!file) return
    setSubmitting(true)
    setError('')
    try {
      await onSubmitFile(file, autoApply)
      onClose()
    } catch (err) {
      setError(err.message || 'Could not parse uploaded file.')
    } finally {
      setSubmitting(false)
      if (fileRef.current) fileRef.current.value = ''
    }
  }

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      subtitle="Multi-format AI intake"
      title="Quick Drop to Timetable"
    >
      <div className="sched-modal-form">
        <p className="sched-preview-summary">
          Paste messy notes, emails, or chat threads — or upload an <code>.ics</code>, <code>.pdf</code> syllabus, or timetable screenshot.
        </p>

        {error && <Alert variant="error" onDismiss={() => setError('')}>{error}</Alert>}

        <form className="sched-modal-form" onSubmit={handleTextSubmit}>
          <textarea
            className="form-input"
            rows={5}
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="e.g. Tomorrow 2pm standup with Alex, Friday 5pm submit compiler lab (90m), and review PRs before noon"
            data-modal-initial-focus
            disabled={submitting}
          />

          <label className="sched-checkbox-row">
            <input
              type="checkbox"
              checked={autoApply}
              onChange={(e) => setAutoApply(e.target.checked)}
              disabled={submitting}
            />
            <span>Auto-apply directly to timetable (skip Triage Inbox)</span>
          </label>

          <div className="sched-modal-actions">
            <input
              ref={fileRef}
              type="file"
              accept=".ics,.pdf,.txt,.md,image/*"
              className="sr-only"
              onChange={handleFileChange}
            />
            <button
              type="button"
              className="secondary-button"
              onClick={() => fileRef.current?.click()}
              disabled={submitting}
            >
              <FileUp size={14} />
              <span>Upload ICS / PDF / Image</span>
            </button>
            <div className="sched-modal-actions-right">
              <button type="button" className="secondary-button" onClick={onClose} disabled={submitting}>
                Cancel
              </button>
              <button type="submit" className="primary-button" disabled={submitting || !text.trim()}>
                <Sparkles size={14} />
                <span>{submitting ? 'Extracting…' : 'Extract & Schedule'}</span>
              </button>
            </div>
          </div>
        </form>
      </div>
    </Modal>
  )
}
