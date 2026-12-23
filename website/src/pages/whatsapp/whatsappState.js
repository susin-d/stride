/** WhatsApp page state — single responsibility: pure updates of the chat and message lists. */
import { normalizeChatId } from '../../components/whatsapp/conversation/utils'

export const MESSAGE_PAGE_SIZE = 50

/** Whether two ids mean the same chat, however they were written. */
export function isSameChat(a, b) {
  return a === b || normalizeChatId(a) === normalizeChatId(b)
}

/** Keep a file that is already on screen when the server's copy only says that it has one. */
function withLocalFile(incoming, current) {
  if (!incoming.media || incoming.media.url || !current?.media?.url) return incoming
  return { ...incoming, media: { ...incoming.media, url: current.media.url } }
}

/** Merge a real message into the feed, replacing the matching optimistic one. */
export function upsertMessage(messages, incoming) {
  let index = messages.findIndex((message) => message.id === incoming.id)
  if (index === -1 && incoming.is_from_me) {
    index = messages.findIndex(
      (message) =>
        message.is_optimistic &&
        message.status === 'pending' &&
        isSameChat(message.chat_id, incoming.chat_id) &&
        message.content === incoming.content,
    )
  }
  if (index === -1) return [...messages, incoming]
  const updated = [...messages]
  updated[index] = withLocalFile(incoming, messages[index])
  return updated
}

/** Put the server's answer in place of the message shown while sending. */
export function replaceOptimistic(messages, tempId, sent) {
  const optimistic = messages.find((message) => message.id === tempId)
  if (!optimistic) return upsertMessage(messages, sent)
  if (messages.some((message) => message.id === sent.id)) {
    return messages.filter((message) => message.id !== tempId)
  }
  return messages.map((message) => (message.id === tempId ? withLocalFile(sent, optimistic) : message))
}

/** Whether messages are missing between what is shown and a freshly loaded newest page. */
export function hasGap(messages, page) {
  if (page.length < MESSAGE_PAGE_SIZE) return false
  const shown = new Set(messages.map((message) => message.id))
  return !page.some((message) => shown.has(message.id))
}

/** Combine the feed with the newest page from the server. */
export function mergeNewestPage(messages, page) {
  const fresh = new Map(page.map((message) => [message.id, message]))
  const known = new Map(messages.map((message) => [message.id, message]))
  const gap = hasGap(messages, page)
  const newestLoaded = page.length ? Date.parse(page[page.length - 1].timestamp) : 0
  const kept = messages.filter(
    (message) =>
      !fresh.has(message.id) &&
      (!gap || message.is_optimistic || Date.parse(message.timestamp) >= newestLoaded),
  )
  return [...kept, ...page.map((message) => withLocalFile(message, known.get(message.id)))]
}

/** Add an older page, leaving out what is already there. */
export function addOlderPage(messages, page) {
  const shown = new Set(messages.map((message) => message.id))
  return [...page.filter((message) => !shown.has(message.id)), ...messages]
}

export function sortByTime(messages) {
  return [...messages].sort((a, b) => Date.parse(a.timestamp || 0) - Date.parse(b.timestamp || 0))
}

/** Refresh the chats of the first page without losing the pages loaded after it. */
export function mergeFirstChatPage(chats, page) {
  if (!page.has_more) return page.items
  const fresh = new Set(page.items.map((chat) => chat.id))
  return [...page.items, ...chats.filter((chat) => !fresh.has(chat.id))]
}

export function addChatPage(chats, page) {
  const known = new Set(chats.map((chat) => chat.id))
  return [...chats, ...page.items.filter((chat) => !known.has(chat.id))]
}

export function patchChat(chats, chatId, changes) {
  return chats.map((chat) => (isSameChat(chat.id, chatId) ? { ...chat, ...changes } : chat))
}

function nextUnreadCount(chat, message, isRead) {
  if (isRead || message.is_from_me) return 0
  const current = chat.unread_count || 0
  return message.is_eve ? current : current + 1
}

/** Show a new message in the chat list. `isRead` means the user is looking at the chat. */
export function applyMessageToChats(chats, message, isRead) {
  return chats.map((chat) => {
    // The same message can be announced twice, for example by the request and by the socket.
    if (!isSameChat(chat.id, message.chat_id) || chat.last_message?.id === message.id) return chat
    const updated = { ...chat, unread_count: nextUnreadCount(chat, message, isRead) }
    const shownTime = Date.parse(chat.last_message?.timestamp || 0)
    if (Date.parse(message.timestamp) < shownTime) return updated
    return { ...updated, last_message: message, updated_at: message.timestamp }
  })
}

export function applyReaction(messages, event) {
  const targetMessage = event.message_id || event.messageId
  const sender = event.sender || event.senderId || 'other'
  const senderName = event.senderName || event.sender_name || null
  return messages.map((message) => {
    if (message.id !== targetMessage) return message
    const reactions = (message.reactions || []).filter(
      (reaction) => reaction.sender !== sender && reaction.sender_id !== sender && reaction.senderId !== sender,
    )
    if (event.emoji) reactions.push({ emoji: event.emoji, sender, sender_name: senderName, count: 1 })
    return { ...message, reactions }
  })
}

export function applyReceipts(messages, event) {
  const targetIds = new Set(event.messageIds || event.message_ids || [])
  if (!messages.some((message) => targetIds.has(message.id))) return messages
  const status = event.status || 'delivered'
  const timestamp = event.timestamp || new Date().toISOString()
  return messages.map((message) => {
    if (!targetIds.has(message.id)) return message
    const arrived = status === 'delivered' || status === 'read'
    return {
      ...message,
      status,
      read_at: status === 'read' ? message.read_at || timestamp : message.read_at,
      delivered_at: arrived ? message.delivered_at || timestamp : message.delivered_at,
    }
  })
}
