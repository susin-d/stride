import { useRef, useState } from 'react'
import { Alert, FormField, Modal, ModalActions } from '../../components/ui'

export function WatchlistForm({ item, onSave, onClose }) {
  const [values, setValues] = useState({
    title: item.title ?? '',
    kind: item.kind ?? 'movie',
    poster_url: item.poster_url ?? '',
    watched: item.watched ?? false,
  })
  const pending = useRef(false)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const update = (name, value) => setValues((current) => ({ ...current, [name]: value }))

  const submit = async (event) => {
    event.preventDefault()
    if (pending.current) return
    const title = values.title.trim()
    if (!title) {
      setError('Enter a title.')
      return
    }
    pending.current = true
    setSaving(true)
    setError('')
    try {
      await onSave(item.id, { ...values, title, poster_url: values.poster_url.trim() || null })
      onClose()
    } catch (failure) {
      setError(failure.message)
    } finally {
      pending.current = false
      setSaving(false)
    }
  }

  return (
    <Modal isOpen title={item.id ? 'Edit title' : 'Add to watchlist'} onClose={saving ? null : onClose}>
      <form className="watchlist-form" onSubmit={submit} aria-busy={saving}>
        <FormField label="Title" htmlFor="watchlist-title">
          <input
            id="watchlist-title"
            value={values.title}
            onChange={(event) => update('title', event.target.value)}
            maxLength={200}
            required
            disabled={saving}
            data-modal-initial-focus
          />
        </FormField>
        <div className="watchlist-form-fields">
          <FormField label="Type" htmlFor="watchlist-kind">
            <select id="watchlist-kind" value={values.kind} disabled={saving} onChange={(event) => update('kind', event.target.value)}>
              <option value="movie">Movie</option>
              <option value="series">Series</option>
            </select>
          </FormField>
          <FormField label="Status" htmlFor="watchlist-status">
            <select id="watchlist-status" value={String(values.watched)} disabled={saving} onChange={(event) => update('watched', event.target.value === 'true')}>
              <option value="false">To watch</option>
              <option value="true">Watched</option>
            </select>
          </FormField>
        </div>
        <FormField label="Poster image URL" htmlFor="watchlist-poster">
          <input
            id="watchlist-poster"
            type="url"
            pattern="https://.+"
            title="Enter a direct HTTPS image link."
            value={values.poster_url}
            onChange={(event) => update('poster_url', event.target.value)}
            placeholder="https://… (optional)"
            maxLength={2048}
            disabled={saving}
          />
        </FormField>
        {error && <Alert variant="error">{error}</Alert>}
        <ModalActions>
          <button className="secondary-button" type="button" onClick={onClose} disabled={saving}>Cancel</button>
          <button className="primary-button" type="submit" disabled={saving}>
            {saving ? 'Saving…' : item.id ? 'Save changes' : 'Add title'}
          </button>
        </ModalActions>
      </form>
    </Modal>
  )
}
