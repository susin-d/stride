import { MessageCircleDashed } from 'lucide-react'

/** Offered in an empty chat; a note once the chat has started. */
export function EveTemporaryChat({ isTemporary, isStarted, onChange }) {
  if (!isTemporary && isStarted) return null
  return (
    <div className={`eve-temporary-chat ${isTemporary ? 'active' : ''}`}>
      {isStarted ? (
        <strong><MessageCircleDashed size={14} aria-hidden="true" /> Temporary chat</strong>
      ) : (
        <button type="button" className="secondary-button" aria-pressed={isTemporary} onClick={() => onChange(!isTemporary)}>
          <MessageCircleDashed size={14} aria-hidden="true" /> Temporary chat
        </button>
      )}
      {isTemporary && <span>Not saved and not remembered. It is gone when you leave it; files and records Eve makes stay.</span>}
    </div>
  )
}
