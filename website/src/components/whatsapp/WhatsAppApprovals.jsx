/** Approvals card — single responsibility: let the user approve or discard what Eve wants to send. */
import '../../styles/components/whatsapp-approvals.css'
import { useState } from 'react'
import { Send, Trash2 } from 'lucide-react'
import { Alert } from '../ui/Alert'
import { isPlaceholderName, normalizeChatId } from './conversation/utils'
import { useWhatsAppApprovals } from './useWhatsAppApprovals'

const NOT_DELIVERED = 'WhatsApp did not take the message. You can try again in the chat.'

/** The number stays visible, because anyone can choose their own name. */
function recipientLabel({ chat_name: name, chat_id: chatId }) {
  if (chatId.endsWith('@g.us')) return `${isPlaceholderName(name) ? 'Group' : name} (group)`
  const number = chatId.endsWith('@s.whatsapp.net') ? `+${normalizeChatId(chatId)}` : ''
  if (isPlaceholderName(name) || name === chatId) return number || 'Unknown contact'
  return number ? `${name} (${number})` : name
}

export function WhatsAppApprovals() {
  const { approvals, approve, discard } = useWhatsAppApprovals()
  const [busyId, setBusyId] = useState(null)
  const [errorText, setErrorText] = useState('')

  const run = async (id, action) => {
    setBusyId(id)
    setErrorText('')
    try {
      const message = await action(id)
      if (message?.status === 'failed') setErrorText(NOT_DELIVERED)
    } catch (error) {
      console.error('Could not handle the WhatsApp approval:', error)
      setErrorText(error.message)
    } finally {
      setBusyId(null)
    }
  }

  if (approvals.length === 0 && !errorText) return null
  return (
    <section className="whatsapp-approvals" aria-label="WhatsApp messages waiting for your approval">
      {errorText && (
        <Alert variant="error" onDismiss={() => setErrorText('')}>
          {errorText}
        </Alert>
      )}
      {approvals.length > 0 && (
        <h2 className="whatsapp-approvals-title" role="status">
          {approvals.length === 1 ? 'Eve wants to send a WhatsApp message' : `Eve wants to send ${approvals.length} WhatsApp messages`}
        </h2>
      )}
      {approvals.map((approval) => (
        <article key={approval.id} className="whatsapp-approval" aria-busy={busyId === approval.id}>
          <p className="whatsapp-approval-recipient">
            To <strong>{recipientLabel(approval)}</strong>
            {approval.as_eve && ', as Eve’s reply'}
          </p>
          <p className="whatsapp-approval-text">{approval.content}</p>
          <div className="whatsapp-approval-actions">
            <button type="button" className="secondary-button" disabled={busyId !== null} onClick={() => run(approval.id, discard)}>
              <Trash2 size={14} /> Discard
            </button>
            <button type="button" className="primary-button" disabled={busyId !== null} onClick={() => run(approval.id, approve)}>
              <Send size={14} /> {busyId === approval.id ? 'Working...' : 'Approve and send'}
            </button>
          </div>
        </article>
      ))}
    </section>
  )
}
