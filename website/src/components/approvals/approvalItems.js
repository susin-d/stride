/** Approval items — single responsibility: describe each waiting message and call for the card. */
import { isPlaceholderName, normalizeChatId } from '../whatsapp/conversation/utils'

/** The number stays visible, because anyone can choose their own name. */
function recipientLabel({ chat_name: name, chat_id: chatId }) {
  if (chatId.endsWith('@g.us')) return `${isPlaceholderName(name) ? 'Group' : name} (group)`
  const number = chatId.endsWith('@s.whatsapp.net') ? `+${normalizeChatId(chatId)}` : ''
  if (isPlaceholderName(name) || name === chatId) return number || 'Unknown contact'
  return number ? `${name} (${number})` : name
}

function messageItem(approval) {
  return {
    id: approval.id,
    kind: 'message',
    title: 'WhatsApp message',
    target: recipientLabel(approval),
    note: approval.as_eve ? 'Sent as Eve’s reply' : '',
    text: approval.content,
    createdAt: approval.created_at,
  }
}

function callItem(approval) {
  return {
    id: approval.id,
    kind: 'call',
    title: 'Phone call',
    target: approval.phone_number,
    note: `Eve says this first, then talks with ${approval.from_eve ? 'you' : 'whoever answers'}`,
    text: approval.message,
    createdAt: approval.created_at,
  }
}

/** Everything that waits, oldest first. */
export function toApprovalItems(messages, calls) {
  return [...messages.map(messageItem), ...calls.map(callItem)].sort(
    (a, b) => Date.parse(a.createdAt) - Date.parse(b.createdAt),
  )
}
