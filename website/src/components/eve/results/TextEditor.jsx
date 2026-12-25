import { useState } from 'react'

const MAX_CHARS = 200_000
const FIELDS = {
  document: { name: 'markdown', label: 'Text in Markdown' },
  code: { name: 'code', label: 'Code' },
}

/** Edits a document or code file. */
export function TextEditor({ artifact, isSaving, onSave, onCancel }) {
  const field = FIELDS[artifact.kind]
  const [title, setTitle] = useState(artifact.title)
  const [text, setText] = useState(artifact.content[field.name])
  const isChanged = title.trim() !== artifact.title || text !== artifact.content[field.name]

  return (
    <form
      className="eve-document-editor"
      onSubmit={(event) => {
        event.preventDefault()
        onSave({ title, content: { ...artifact.content, [field.name]: text } })
      }}
    >
      <label htmlFor="artifact-title">Title</label>
      <input id="artifact-title" value={title} onChange={(event) => setTitle(event.target.value)} maxLength={200} required />
      <label htmlFor="artifact-text">{field.label}</label>
      <textarea id="artifact-text" value={text} onChange={(event) => setText(event.target.value)} maxLength={MAX_CHARS} spellCheck={artifact.kind === 'document'} />
      <div className="eve-document-editor-actions">
        <button type="button" className="secondary-button" onClick={onCancel} disabled={isSaving}>Cancel</button>
        <button type="submit" className="primary-button" disabled={isSaving || !isChanged}>{isSaving ? 'Saving…' : 'Save'}</button>
      </div>
    </form>
  )
}
