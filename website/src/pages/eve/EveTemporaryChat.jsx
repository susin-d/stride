import { MessageCircleDashed } from 'lucide-react'

/** Offered in an empty chat; a note once the chat has started. */
export function EveTemporaryChat({ isTemporary, isStarted, onChange }) {
  if (!isTemporary && isStarted) return null
  return (
    <div className={`eve-temporary-chat ${isTemporary ? 'active' : ''}`}>
      {isStarted ? (
        <strong aria-label="Temporary chat" title="Temporary chat">
          <MessageCircleDashed size={15} aria-hidden="true" />
        </strong>
      ) : (
        <button
          type="button"
          className="icon-button"
          aria-label="Temporary chat"
          title="Temporary chat"
          aria-pressed={isTemporary}
          onClick={() => onChange(!isTemporary)}
        >
          <MessageCircleDashed size={16} aria-hidden="true" />
        </button>
      )}
      {isTemporary && <span>Not saved and not remembered. It is gone when you leave it; files and records Eve makes stay.</span>}
    </div>
  )
}
