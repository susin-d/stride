import { useEffect, useRef, useState } from 'react'

export function EveMessageEditor({ content, onSave, onCancel }) {
  const [text, setText] = useState(content)
  const fieldRef = useRef(null)
  useEffect(() => { fieldRef.current?.focus() }, [])

  const save = (event) => {
    event.preventDefault()
    if (text.trim()) onSave(text.trim())
  }

  return (
    <form className="eve-message-editor" onSubmit={save}>
      <textarea
        ref={fieldRef}
        value={text}
        rows={4}
        aria-label="Edit your message"
        onChange={(event) => setText(event.target.value)}
        onKeyDown={(event) => { if (event.key === 'Escape') onCancel() }}
      />
      <p>Eve answers the changed message again. Her last reply is replaced.</p>
      <div>
        <button type="button" className="secondary-button" onClick={onCancel}>Cancel</button>
        <button type="submit" className="primary-button" disabled={!text.trim()}>Send</button>
      </div>
    </form>
  )
}
