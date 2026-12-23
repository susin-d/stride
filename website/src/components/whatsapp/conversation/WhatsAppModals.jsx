/** Modals — single responsibility: message info, lightbox and reactions modals. */
import { useState } from 'react'
import { Check, CheckCheck, X } from 'lucide-react'
import { WhatsAppAvatar } from '../WhatsAppAvatar'
import { WhatsAppLightbox } from './WhatsAppLightbox'

function formatDateTime(value, fallback) {
  return value ? new Date(value).toLocaleString() : fallback
}

function MessageInfo({ message, onClose }) {
  const isRead = message.status === 'read'
  const isDelivered = isRead || message.status === 'delivered'
  const isSent = isDelivered || message.status === 'sent'
  const steps = [
    { key: 'read', label: 'Read', Icon: CheckCheck, text: isRead ? formatDateTime(message.read_at, 'Read') : 'Not read yet' },
    {
      key: 'delivered',
      label: 'Delivered',
      Icon: CheckCheck,
      text: isDelivered ? formatDateTime(message.delivered_at, 'Delivered') : 'Pending',
    },
    { key: 'sent', label: 'Sent', Icon: Check, text: isSent ? formatDateTime(message.timestamp, 'Sent') : 'Not sent' },
  ]
  return (
    <div className="whatsapp-info-modal-backdrop" onClick={onClose}>
      <div className="whatsapp-info-modal" role="dialog" aria-modal="true" aria-label="Message info" onClick={(event) => event.stopPropagation()}>
        <div className="whatsapp-info-modal-header">
          <h3>Message Info</h3>
          <button type="button" className="whatsapp-icon-btn small" onClick={onClose} aria-label="Close message info">
            <X size={16} />
          </button>
        </div>
        <div className="whatsapp-info-modal-body">
          <div className="whatsapp-info-row">
            <span className="info-label">Sender</span>
            <span className="info-value">{message.is_from_me ? 'You' : message.sender_name || 'Contact'}</span>
          </div>
          <div className="whatsapp-info-row">
            <span className="info-label">Length</span>
            <span className="info-value">{message.content?.length || 0} characters</span>
          </div>
          <div className="whatsapp-info-status-section">
            {steps.map(({ key, label, Icon, text }) => (
              <div key={key} className="whatsapp-info-status-item">
                <div className="whatsapp-info-status-title">
                  <Icon size={16} className={`status-icon ${key}`} />
                  <span>{label}</span>
                </div>
                <span className="whatsapp-info-status-time">{text}</span>
              </div>
            ))}
          </div>
          <div className="whatsapp-info-preview-box">
            <p>{message.content}</p>
          </div>
        </div>
      </div>
    </div>
  )
}

function ReactionList({ reactions, onClose, resolveReactionSender }) {
  const [selectedEmoji, setSelectedEmoji] = useState(null)
  const emojis = [...new Set(reactions.map((reaction) => reaction.emoji))]
  const shown = selectedEmoji ? reactions.filter((reaction) => reaction.emoji === selectedEmoji) : reactions
  return (
    <div className="whatsapp-info-modal-backdrop" onClick={onClose}>
      <div className="whatsapp-reaction-modal" role="dialog" aria-modal="true" aria-label="Reactions" onClick={(event) => event.stopPropagation()}>
        <div className="whatsapp-reaction-modal-header">
          <div className="whatsapp-reaction-modal-tabs">
            <button type="button" className={`whatsapp-reaction-tab ${selectedEmoji ? '' : 'active'}`} onClick={() => setSelectedEmoji(null)}>
              All ({reactions.length})
            </button>
            {emojis.map((emoji) => (
              <button
                key={emoji}
                type="button"
                className={`whatsapp-reaction-tab ${selectedEmoji === emoji ? 'active' : ''}`}
                onClick={() => setSelectedEmoji(emoji)}
              >
                {emoji} {reactions.filter((reaction) => reaction.emoji === emoji).length}
              </button>
            ))}
          </div>
          <button type="button" className="whatsapp-icon-btn small" onClick={onClose} title="Close" aria-label="Close reactions">
            <X size={16} />
          </button>
        </div>
        <div className="whatsapp-reaction-modal-list">
          {shown.map((reaction, index) => {
            const sender = resolveReactionSender(reaction)
            return (
              <div key={index} className="whatsapp-reaction-user-row">
                <WhatsAppAvatar name={sender.name} url={sender.avatar} iconSize={14} className="small" />
                <div className="whatsapp-reaction-user-name">
                  <span className="whatsapp-reaction-person-title">{sender.name}</span>
                </div>
                <span className="whatsapp-reaction-emoji-badge">{reaction.emoji}</span>
              </div>
            )
          })}
        </div>
      </div>
    </div>
  )
}

export function WhatsAppModals({
  infoMessage,
  onCloseInfo,
  mediaMessage,
  onCloseMedia,
  reactionMessage,
  onCloseReactions,
  resolveReactionSender,
  onDownload,
}) {
  return (
    <>
      {infoMessage && <MessageInfo message={infoMessage} onClose={onCloseInfo} />}
      {mediaMessage && <WhatsAppLightbox message={mediaMessage} onClose={onCloseMedia} onDownload={onDownload} />}
      {reactionMessage && (
        <ReactionList reactions={reactionMessage.reactions} onClose={onCloseReactions} resolveReactionSender={resolveReactionSender} />
      )}
    </>
  )
}
