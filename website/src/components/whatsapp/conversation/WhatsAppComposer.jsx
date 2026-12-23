/** Composer — single responsibility: message input and attachments. */
import { useRef } from 'react'
import { Bot, Paperclip, Send, Smile, Sparkles, X } from 'lucide-react'
import { WhatsAppQuotedText } from './WhatsAppQuotedText'

export function WhatsAppComposer({
  isEve,
  inputText,
  setInputText,
  replyingTo,
  onCancelReply,
  showEmojiPicker,
  setShowEmojiPicker,
  isDrafting,
  onGenerateDraft,
  onSubmit,
  onSendExpression,
  onSendFile,
}) {
  const fileInputRef = useRef(null)

  const handleApplyEveDraft = async () => {
    const draft = await onGenerateDraft()
    if (draft) setInputText(draft)
  }

  const handleFileChange = (event) => {
    const [file] = event.target.files
    // Lets the same file be picked again.
    event.target.value = ''
    if (file) onSendFile(file)
  }

  return (
    <>
      {!isEve && (
        <div className="whatsapp-eve-prompt-bar">
          <div className="whatsapp-eve-prompt-label">
            <Bot size={16} />
            <span>Need assistance responding?</span>
          </div>
          <button type="button" className="whatsapp-eve-btn" onClick={handleApplyEveDraft} disabled={isDrafting}>
            <Sparkles size={12} />
            {isDrafting ? 'Drafting reply...' : 'Ask Eve to draft reply'}
          </button>
        </div>
      )}

      {replyingTo && (
        <div className="whatsapp-replying-banner">
          <div className="whatsapp-replying-content">
            <span className="whatsapp-replying-title">Replying to {replyingTo.is_from_me ? 'yourself' : replyingTo.sender_name || 'Contact'}</span>
            <p className="whatsapp-replying-text">
              <WhatsAppQuotedText message={replyingTo} />
            </p>
          </div>
          {replyingTo.media?.thumbnail_base64 && (
            <div className="whatsapp-quoted-thumb-wrapper whatsapp-quoted-thumb-wrapper--spaced">
              <img src={replyingTo.media.thumbnail_base64} alt="Attachment preview" className="whatsapp-quoted-thumb" />
            </div>
          )}
          <button type="button" className="whatsapp-icon-btn small" onClick={onCancelReply} title="Cancel reply" aria-label="Cancel reply">
            <X size={14} />
          </button>
        </div>
      )}

      {showEmojiPicker && (
        <div className="whatsapp-media-tray">
          <div className="whatsapp-media-tray-tabs">
            <span className="whatsapp-media-tray-title">Quick Select</span>
          </div>
          <div className="whatsapp-media-tray-emojis">
            {['👍', '❤️', '😂', '😮', '😢', '🙏', '🔥', '🎉', '😊', '🚀', '✅', '💯', '✨', '👏', '🤝', '💡', '📌', '⚡'].map((emoji) => (
              <button key={emoji} type="button" className="whatsapp-emoji-btn" onClick={() => setInputText((prev) => prev + emoji)}>
                {emoji}
              </button>
            ))}
          </div>
          <div className="whatsapp-media-tray-stickers">
            <span className="whatsapp-tray-label">Quick Mentions / Tags</span>
            <div className="whatsapp-tray-row">
              {['@eve', '@susindran', '@susin', '@mynumber', '@myjid'].map((tag) => (
                <button
                  key={tag}
                  type="button"
                  className="whatsapp-quick-tag-btn"
                  onClick={() => setInputText((prev) => (prev ? `${prev.trim()} ${tag} ` : `${tag} `))}
                  title={`Insert ${tag}`}
                >
                  {tag}
                </button>
              ))}
            </div>
          </div>
          <div className="whatsapp-media-tray-stickers">
            <span className="whatsapp-tray-label">Quick Stickers / Expressions</span>
            <div className="whatsapp-tray-row">
              {['🤖', '🌟', '🎯', '💫', '🪄', '💎', '🚀', '🛡️'].map((stk) => (
                <button
                  key={stk}
                  type="button"
                  className="whatsapp-sticker-btn"
                  onClick={() => onSendExpression(stk)}
                  title={`Send ${stk}`}
                >
                  {stk}
                </button>
              ))}
            </div>
          </div>
        </div>
      )}

      <form className="whatsapp-composer" onSubmit={onSubmit}>
        <input type="file" ref={fileInputRef} onChange={handleFileChange} className="whatsapp-composer-file-input" aria-label="Attach a file" />
        <button type="button" className="whatsapp-icon-btn" onClick={() => setShowEmojiPicker((prev) => !prev)} title="Emojis" aria-label="Toggle emoji picker">
          <Smile size={18} />
        </button>
        <button type="button" className="whatsapp-icon-btn" onClick={() => fileInputRef.current?.click()} title="Attach media or document" aria-label="Attach media or document">
          <Paperclip size={18} />
        </button>
        <input
          type="text"
          className="whatsapp-composer-input"
          aria-label="Message"
          placeholder={isEve ? 'Message Eve or request workspace actions...' : 'Type a message...'}
          value={inputText}
          onChange={(e) => setInputText(e.target.value)}
        />
        <button type="submit" className="whatsapp-send-btn" disabled={!inputText.trim()} title="Send message" aria-label="Send message">
          <Send size={16} />
        </button>
      </form>
    </>
  )
}
