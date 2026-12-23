/** Message bubble — single responsibility: render one WhatsApp message. */
import { memo, useState } from 'react'
import { AlertCircle, Check, CheckCheck, ChevronDown, Clock, CornerUpLeft, ExternalLink, Pin, Star } from 'lucide-react'
import { Markdown } from '../../ui/Markdown'
import { WhatsAppAttachment } from './WhatsAppAttachment'
import { WhatsAppMessageMenu } from './WhatsAppMessageMenu'
import { WhatsAppQuotedText } from './WhatsAppQuotedText'
import { extractFirstUrl, formatMessageContent, formatMessageTime, formatReactions, formatSenderName, getSenderInitial } from './utils'

// Below this much room the menu opens upwards.
const MENU_HEIGHT_PX = 260
const HIGHLIGHT_MS = 1600

function menuPlacementAt(bottom) {
  return window.innerHeight - bottom < MENU_HEIGHT_PX ? 'top' : 'bottom'
}

function jumpToMessage(messageId) {
  const element = document.getElementById(`whatsapp-msg-${messageId}`)
  if (!element) return
  element.scrollIntoView({ behavior: 'smooth', block: 'center' })
  element.classList.add('whatsapp-message-highlight')
  setTimeout(() => element.classList.remove('whatsapp-message-highlight'), HIGHLIGHT_MS)
}

function SenderAvatar({ name, avatarUrl }) {
  const [isBroken, setIsBroken] = useState(false)
  return (
    <div className="whatsapp-sender-avatar" title={name || 'Sender'}>
      {avatarUrl && !isBroken ? (
        <img
          src={avatarUrl}
          alt={name || 'Sender'}
          className="whatsapp-sender-avatar-img"
          loading="lazy"
          decoding="async"
          referrerPolicy="no-referrer"
          onError={() => setIsBroken(true)}
        />
      ) : (
        <div className="whatsapp-sender-avatar-fallback">{getSenderInitial(name)}</div>
      )}
    </div>
  )
}

function QuotedMessage({ message }) {
  const name = message.is_from_me ? 'You' : formatSenderName(message.sender_name, message.sender_id)
  const thumbnail = message.media?.thumbnail_base64
  return (
    <button
      type="button"
      className="whatsapp-quoted-preview whatsapp-quoted-clickable"
      onClick={() => jumpToMessage(message.id)}
      title="Click to jump to quoted message"
    >
      <span className="whatsapp-quoted-body">
        {name && <span className="whatsapp-quoted-sender">{name}</span>}
        <span className="whatsapp-quoted-text">
          <WhatsAppQuotedText message={message} />
        </span>
      </span>
      {thumbnail && (
        <span className="whatsapp-quoted-thumb-wrapper">
          <img src={thumbnail} alt="Quoted media preview" className="whatsapp-quoted-thumb" />
        </span>
      )}
    </button>
  )
}

function LinkPreview({ content }) {
  const link = extractFirstUrl(content)
  if (!link) return null
  return (
    <a href={link.url} target="_blank" rel="noopener noreferrer" className="whatsapp-link-preview-card">
      <div className="whatsapp-link-preview-icon">
        <ExternalLink size={16} />
      </div>
      <div className="whatsapp-link-preview-body">
        <span className="whatsapp-link-preview-host">{link.hostname}</span>
        <span className="whatsapp-link-preview-url">{link.url}</span>
      </div>
    </a>
  )
}

const STATUS_ICONS = {
  pending: { Icon: Clock, label: 'Sending' },
  sent: { Icon: Check, label: 'Sent' },
  delivered: { Icon: CheckCheck, label: 'Delivered', className: 'whatsapp-check-muted' },
  read: { Icon: CheckCheck, label: 'Read' },
  failed: { Icon: AlertCircle, label: 'Not sent' },
}

function DeliveryStatus({ status }) {
  const { Icon, label, className } = STATUS_ICONS[status] || STATUS_ICONS.sent
  return (
    <span className="whatsapp-message-status" title={label}>
      <Icon size={14} className={className} aria-label={label} role="img" />
    </span>
  )
}

/** Memoised: with stable `actions`, only bubbles whose message changed render again. */
export const WhatsAppMessageBubble = memo(function WhatsAppMessageBubble({
  msg,
  isGroup,
  quotedMsg,
  isMenuOpen,
  menuPlacement,
  menuRef,
  reactionTitle,
  actions,
}) {
  const [isHovered, setIsHovered] = useState(false)
  const isOutgoing = msg.is_from_me
  const isEve = msg.is_eve || msg.sender_id === 'eve'
  const showSender = !isOutgoing && isGroup
  const senderName = showSender ? formatSenderName(msg.sender_name, msg.sender_id) : ''
  const reactions = formatReactions(msg.reactions)

  const handleContextMenu = (event) => {
    event.preventDefault()
    event.stopPropagation()
    actions.openMenu(msg.id, menuPlacementAt(event.clientY))
  }

  const handleMenuButton = (event) => {
    event.stopPropagation()
    if (isMenuOpen) actions.closeMenu()
    else actions.openMenu(msg.id, menuPlacementAt(event.currentTarget.getBoundingClientRect().bottom))
  }

  return (
    <div className={`whatsapp-message-row ${isOutgoing ? 'outgoing' : 'incoming'}`}>
      {showSender && <SenderAvatar name={senderName} avatarUrl={msg.sender_avatar_url} />}
      <div
        id={`whatsapp-msg-${msg.id}`}
        className={`whatsapp-message-wrapper ${isOutgoing ? 'outgoing' : 'incoming'} ${isEve ? 'is-eve' : ''}`}
        onMouseEnter={() => setIsHovered(true)}
        onMouseLeave={() => setIsHovered(false)}
      >
        <div className="whatsapp-message-bubble-container">
          {(isHovered || isMenuOpen) && (
            <div className="whatsapp-bubble-menu-container">
              <button type="button" className="whatsapp-bubble-menu-btn" onClick={handleMenuButton} title="Message menu" aria-label="Message menu">
                <ChevronDown size={14} />
              </button>
              {isMenuOpen && <WhatsAppMessageMenu msg={msg} placement={menuPlacement} menuRef={menuRef} actions={actions} />}
            </div>
          )}

          <div className="whatsapp-message-bubble" onContextMenu={handleContextMenu}>
            {senderName && <div className="whatsapp-sender-name">{senderName}</div>}
            {msg.is_forwarded && (
              <div className="whatsapp-forwarded-tag">
                <CornerUpLeft size={13} className="whatsapp-forwarded-flip" />
                <span>Forwarded</span>
              </div>
            )}
            {quotedMsg && <QuotedMessage message={quotedMsg} />}
            {msg.media && <WhatsAppAttachment message={msg} onOpen={actions.openMedia} onDownload={actions.download} />}
            <LinkPreview content={msg.content} />
            {msg.content && (
              <div className="whatsapp-message-text">
                <Markdown content={formatMessageContent(msg.content)} />
              </div>
            )}
            <div className="whatsapp-message-meta">
              {msg.is_pinned && <Pin size={11} className="whatsapp-star-icon" />}
              {msg.is_starred && <Star size={11} fill="currentColor" className="whatsapp-star-icon" />}
              <span>{formatMessageTime(msg.timestamp)}</span>
              {isOutgoing && <DeliveryStatus status={msg.status} />}
            </div>
          </div>

          {reactions && (
            <div className="whatsapp-reactions-badge-list">
              <button type="button" className="whatsapp-reaction-pill" onClick={() => actions.showReactions(msg)} title={reactionTitle}>
                <span className="whatsapp-reaction-emojis">{reactions.emojis.join(' ')}</span>
                {reactions.totalCount > 1 && <span className="whatsapp-reaction-count">{reactions.totalCount}</span>}
              </button>
            </div>
          )}
          {msg.status === 'failed' && (
            <button type="button" className="whatsapp-retry-btn" onClick={() => actions.retry(msg)}>
              <AlertCircle size={13} /> Not sent. Try again
            </button>
          )}
        </div>
      </div>
    </div>
  )
})
