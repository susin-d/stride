import { useState } from 'react'
import { ArrowRight, Check, MessageSquare, Pencil, Pin, PinOff, Trash2, X } from 'lucide-react'

const MAX_TITLE_CHARS = 120

function TitleForm({ title, onSave, onCancel }) {
  const [draft, setDraft] = useState(title)
  return (
    <form
      className="eve-session-title-form"
      onSubmit={(event) => {
        event.preventDefault()
        if (draft.trim()) onSave(draft.trim())
      }}
      onKeyDown={(event) => { if (event.key === 'Escape') onCancel() }}
    >
      <input autoFocus value={draft} onChange={(event) => setDraft(event.target.value)} onFocus={(event) => event.target.select()} maxLength={MAX_TITLE_CHARS} aria-label="Name of the chat" />
      <button type="submit" className="icon-button" disabled={!draft.trim()} aria-label="Save the name"><Check size={14} /></button>
      <button type="button" className="icon-button" onClick={onCancel} aria-label="Cancel"><X size={14} /></button>
    </form>
  )
}

/** A saved chat. `onChange` gets the new title or whether it is pinned. */
export function EveSessionCard({ session, isActive, isDisabled, onOpen, onChange, onRemove }) {
  const [isRenaming, setIsRenaming] = useState(false)
  const { title, preview, pinned, updated_at: updatedAt } = session
  const PinIcon = pinned ? PinOff : Pin

  return (
    <li className={`eve-session-card ${isActive ? 'active' : ''}`}>
      <div className="eve-session-card-header">
        <div className="eve-session-badge">
          {pinned ? <Pin size={13} aria-hidden="true" /> : <MessageSquare size={13} aria-hidden="true" />}
          <span>{isActive ? 'Current Chat' : pinned ? 'Pinned' : 'Saved Chat'}</span>
        </div>
        <div className="eve-session-tools">
          <button type="button" className="icon-button" onClick={() => onChange({ pinned: !pinned })} aria-label={`${pinned ? 'Unpin' : 'Pin'} ${title}`} title={pinned ? 'Unpin' : 'Pin to the top'}><PinIcon size={13} /></button>
          <button type="button" className="icon-button" onClick={() => setIsRenaming(true)} aria-label={`Rename ${title}`} title="Rename"><Pencil size={13} /></button>
          <button type="button" className="eve-card-delete-btn" onClick={onRemove} disabled={isDisabled} aria-label={`Delete conversation ${title}`} title="Delete conversation"><Trash2 size={13} /></button>
        </div>
      </div>

      {isRenaming ? (
        <TitleForm
          title={title}
          onCancel={() => setIsRenaming(false)}
          onSave={(changed) => {
            setIsRenaming(false)
            onChange({ title: changed })
          }}
        />
      ) : (
        <h3 className="eve-session-card-title">{title}</h3>
      )}
      <p className="eve-session-card-preview">{preview || 'No preview available'}</p>
      {updatedAt && (
        <time className="eve-session-card-time" dateTime={updatedAt}>
          Updated {new Date(updatedAt).toLocaleDateString(undefined, { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })}
        </time>
      )}
      <div className="eve-session-card-actions">
        <button type="button" className="secondary-button" onClick={onOpen} disabled={isDisabled}>
          <span>{isActive ? 'Continue Conversation' : 'Resume Chat'}</span>
          <ArrowRight size={13} aria-hidden="true" />
        </button>
      </div>
    </li>
  )
}
