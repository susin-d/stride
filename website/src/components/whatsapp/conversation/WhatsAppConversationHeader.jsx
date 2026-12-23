/** Header — single responsibility: conversation header with contact info and actions. */
import { ArrowLeft, Info, Loader2, Search, Sparkles } from 'lucide-react'
import { WhatsAppAvatar } from '../WhatsAppAvatar'
import { chatDisplayName } from './utils'

function Subtitle({ chat, isEve, typingText, formatParticipantsSubtitle }) {
  if (typingText) {
    return (
      <span className="whatsapp-typing-text">
        <span className="whatsapp-typing-dots">● ● ●</span> {typingText}
      </span>
    )
  }
  if (isEve) return 'AI Workspace Assistant • Always active'
  if (chat.is_group) return formatParticipantsSubtitle(chat.participants)
  return chat.phone_number || 'WhatsApp contact'
}

export function WhatsAppConversationHeader({
  chat,
  isEve,
  isTyping,
  typingText,
  isSearchOpen,
  onToggleSearch,
  isSummarizing,
  onBack,
  onOpenInfoDrawer,
  onSummarizeChat,
  formatParticipantsSubtitle,
}) {
  return (
    <div className="whatsapp-main-header">
      <button type="button" className="whatsapp-icon-btn whatsapp-back-btn" onClick={onBack} title="Back to chats" aria-label="Back to chats">
        <ArrowLeft size={18} />
      </button>
      <button
        type="button"
        className="whatsapp-contact-header"
        onClick={onOpenInfoDrawer}
        title={chat.is_group ? 'Click to view group details and participants' : 'Click to view contact info'}
      >
        <WhatsAppAvatar name={chat.name} url={chat.avatar_url} isEve={isEve} isGroup={chat.is_group} />
        <div className="whatsapp-contact-details">
          <h3 title={chat.name}>{chatDisplayName(chat) || 'Conversation'}</h3>
          <span className={`whatsapp-contact-subtitle ${isTyping ? 'is-typing' : ''}`} title={chat.participants?.join(', ')}>
            <Subtitle chat={chat} isEve={isEve} typingText={typingText} formatParticipantsSubtitle={formatParticipantsSubtitle} />
          </span>
        </div>
      </button>

      <div className="whatsapp-header-actions">
        <button
          type="button"
          className={`whatsapp-icon-btn ${isSearchOpen ? 'active' : ''}`}
          title="Search in chat"
          aria-label="Search in chat"
          onClick={onToggleSearch}
        >
          <Search size={16} />
        </button>
        {!isEve && (
          <button
            type="button"
            className="secondary-button whatsapp-summarize-btn"
            disabled={isSummarizing}
            onClick={() => onSummarizeChat(chat.id)}
            title={isSummarizing ? 'Summarizing conversation...' : 'Summarize conversation with Eve'}
            aria-label="Summarize conversation with Eve"
          >
            {isSummarizing ? <Loader2 size={14} className="spin" /> : <Sparkles size={14} />}
            <span>{isSummarizing ? 'Summarizing...' : 'Summarize'}</span>
          </button>
        )}
        <button type="button" className="whatsapp-icon-btn" onClick={onOpenInfoDrawer} title="Chat info & settings" aria-label="Chat info and settings">
          <Info size={16} />
        </button>
      </div>
    </div>
  )
}
