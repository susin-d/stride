import { useEffect, useState } from 'react'
import { SlidersHorizontal } from 'lucide-react'
import { Alert } from '../../components/ui'
import { getEveInstructions, saveEveInstructions } from '../../lib/eveApi'

const MAX_CHARS = 1500
const FIELDS = [
  { name: 'about_user', label: 'What should Eve know about you?', placeholder: 'e.g. I study management in Chennai and write in British English.' },
  { name: 'answer_style', label: 'How should Eve answer?', placeholder: 'e.g. Short answers first, details only when I ask.' },
]

/** What Eve keeps in mind in every chat. */
export function EveInstructionsCard() {
  const [saved, setSaved] = useState(null)
  const [draft, setDraft] = useState({ about_user: '', answer_style: '' })
  const [isSaving, setIsSaving] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    let isCurrent = true
    getEveInstructions()
      .then((loaded) => {
        if (!isCurrent) return
        setSaved(loaded)
        setDraft(loaded)
      })
      .catch((loadError) => { if (isCurrent) setError(loadError.message) })
    return () => { isCurrent = false }
  }, [])

  const isChanged = saved && FIELDS.some(({ name }) => draft[name].trim() !== saved[name])
  const save = async (event) => {
    event.preventDefault()
    setIsSaving(true)
    setError('')
    try {
      const stored = await saveEveInstructions(draft)
      setSaved(stored)
      setDraft(stored)
    } catch (saveError) {
      setError(saveError.message)
    } finally {
      setIsSaving(false)
    }
  }

  return (
    <form className="eve-memory-composer-card eve-instructions-card" onSubmit={save}>
      <div className="eve-memory-composer-heading">
        <SlidersHorizontal size={16} aria-hidden="true" />
        <span>Custom instructions for all chats</span>
      </div>
      <div className="eve-memory-create-form">
        {FIELDS.map(({ name, label, placeholder }) => (
          <label key={name}>
            {label}
            <textarea rows={2} value={draft[name]} placeholder={placeholder} maxLength={MAX_CHARS} disabled={!saved || isSaving} onChange={(event) => setDraft({ ...draft, [name]: event.target.value })} />
          </label>
        ))}
        {error && <Alert variant="error">{error}</Alert>}
        <div className="eve-memory-form-footer">
          <span className="eve-char-counter" role="status">{saved && !isChanged && (saved.about_user || saved.answer_style) ? 'Saved' : ''}</span>
          <button type="submit" className="primary-button" disabled={!isChanged || isSaving}>{isSaving ? 'Saving…' : 'Save'}</button>
        </div>
      </div>
    </form>
  )
}
