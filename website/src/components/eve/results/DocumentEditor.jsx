import { useState } from 'react'

const MAX_CHARS = 200_000

export function DocumentEditor({ artifact, isSaving, onSave, onCancel }) {
  const [title, setTitle] = useState(artifact.title)
  const [markdown, setMarkdown] = useState(artifact.content.markdown)
  const isChanged = title.trim() !== artifact.title || markdown !== artifact.content.markdown

  return (
    <form
      className="eve-document-editor"
      onSubmit={(event) => {
        event.preventDefault()
        onSave({ title, content: { markdown } })
      }}
    >
      <label htmlFor="artifact-title">Title</label>
      <input id="artifact-title" value={title} onChange={(event) => setTitle(event.target.value)} maxLength={200} required />
      <label htmlFor="artifact-text">Text in Markdown</label>
      <textarea id="artifact-text" value={markdown} onChange={(event) => setMarkdown(event.target.value)} maxLength={MAX_CHARS} spellCheck />
      <div className="eve-document-editor-actions">
        <button type="button" className="secondary-button" onClick={onCancel} disabled={isSaving}>Cancel</button>
        <button type="submit" className="primary-button" disabled={isSaving || !isChanged}>{isSaving ? 'Saving…' : 'Save'}</button>
      </div>
    </form>
  )
}
