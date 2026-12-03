import { useState } from 'react'
import { Loader2, Send, X } from 'lucide-react'

export function ComposePanel({ replyTo, onSend, onClose, isSending }) {
  const [to, setTo] = useState(replyTo?.from || '')
  const [subject, setSubject] = useState(replyTo ? `Re: ${replyTo.subject}` : '')
  const [body, setBody] = useState('')

  const handleSend = () => {
    if (!to.trim() || !subject.trim() || !body.trim()) return
    onSend({
      to: to.trim(),
      subject: subject.trim(),
      body: body.trim(),
      reply_to_message_id: replyTo?.id,
      thread_id: replyTo?.threadId,
    })
  }

  return (
    <div className="mail-compose-panel" aria-busy={isSending}>
      <div className="mail-compose-header">
        <span className="mail-compose-title">{replyTo ? 'Reply' : 'New Message'}</span>
        <button type="button" className="icon-button" onClick={onClose} title="Close">
          <X size={16} />
        </button>
      </div>
      <div className="mail-compose-fields">
        <label className="mail-compose-field">
          <span>To</span>
          <input value={to} onChange={(e) => setTo(e.target.value)}  />
        </label>
        <label className="mail-compose-field">
          <span>Subject</span>
          <input value={subject} onChange={(e) => setSubject(e.target.value)}  />
        </label>
        <textarea
          className="mail-compose-body"
          aria-label="Message"
          value={body}
          onChange={(e) => setBody(e.target.value)}
          rows={6}
        />
      </div>
      <div className="mail-compose-actions">
        <button
          type="button"
          className="primary-button"
          onClick={handleSend}
          disabled={isSending || !to.trim() || !subject.trim() || !body.trim()}
        >
          {isSending ? <Loader2 size={14} className="mail-spin" /> : <Send size={14} />}
          {isSending ? 'Sending…' : 'Send'}
        </button>
        <button type="button" className="secondary-button" onClick={onClose}>
          Cancel
        </button>
      </div>
    </div>
  )
}
