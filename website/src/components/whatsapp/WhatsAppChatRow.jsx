/** Chat row — single responsibility: show one chat in the list. */
import { memo } from 'react'
import { BellOff, Pin } from 'lucide-react'
import { WhatsAppAvatar } from './WhatsAppAvatar'
import { chatDisplayName, formatSenderName } from './conversation/utils'

function formatChatTime(isoString) {
  if (!isoString) return ''
  const date = new Date(isoString)
  if (date.toDateString() === new Date().toDateString()) {
    return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
  }
  return date.toLocaleDateString([], { month: 'numeric', day: 'numeric' })
}

function MessagePreview({ message, isGroup }) {
  const sender = message.is_from_me ? 'You' : isGroup ? formatSenderName(message.sender_name) : ''
  return (
    <>
      {sender && <span className="whatsapp-chat-preview-strong">{sender}: </span>}
      {message.content || (message.media ? `[${message.media.type}]` : '')}
    </>
  )
}

/** Memoised: a new message renders its own chat again, not the whole list. */
export const WhatsAppChatRow = memo(function WhatsAppChatRow({ chat, isActive, onSelect, onOpenMenu }) {
  const isEve = chat.is_eve || chat.id === 'eve'

  const handleContextMenu = (event) => {
    event.preventDefault()
    event.stopPropagation()
    onOpenMenu(chat.id, event.clientX, event.clientY)
  }

  return (
    <button
      type="button"
      className={`whatsapp-chat-item ${isActive ? 'active' : ''}`}
      onClick={() => onSelect(chat.id)}
      onContextMenu={handleContextMenu}
      aria-current={isActive ? 'true' : undefined}
      aria-label={`Open chat with ${chat.name || 'conversation'}`}
    >
      <WhatsAppAvatar name={chat.name} url={chat.avatar_url} isEve={isEve} isGroup={chat.is_group} />
      <div className="whatsapp-chat-info">
        <div className="whatsapp-chat-top">
          <span className="whatsapp-chat-name" title={chat.name}>
            {chat.pinned && <Pin size={12} className="whatsapp-chat-pin" />}
            {chat.is_muted && <BellOff size={12} className="whatsapp-chat-muted" />}
            {chatDisplayName(chat)}
          </span>
          <span className="whatsapp-chat-time">{formatChatTime(chat.last_message?.timestamp)}</span>
        </div>
        <div className="whatsapp-chat-bottom">
          <p className="whatsapp-chat-preview">
            {chat.last_message ? (
              <MessagePreview message={chat.last_message} isGroup={chat.is_group} />
            ) : isEve ? (
              'Ask Eve anything or manage workspace...'
            ) : (
              'No messages yet'
            )}
          </p>
          {chat.unread_count > 0 && <span className="whatsapp-unread-badge">{chat.unread_count}</span>}
        </div>
      </div>
    </button>
  )
})
