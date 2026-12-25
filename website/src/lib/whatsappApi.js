import { apiRequest } from './request'

// The server gives WhatsApp up to 70 seconds, because attachments are uploaded before it answers.
const SEND_TIMEOUT_MS = 75_000

function messagePath(chatId, messageId) {
  return `/whatsapp/chats/${encodeURIComponent(chatId)}/messages/${encodeURIComponent(messageId)}`
}

export async function fetchWhatsAppStatus({ force = false } = {}) {
  return apiRequest('/whatsapp/status', {
    method: 'GET',
    useCacheTtl: force ? 0 : 15_000,
    errorMessage: 'Could not fetch WhatsApp connection status.',
  })
}

export async function initiateWhatsAppPairing(phoneNumber = null) {
  return apiRequest('/whatsapp/pair', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ phone_number: phoneNumber }),
    invalidate: ['/whatsapp/status'],
    errorMessage: 'Could not initiate WhatsApp pairing.',
  })
}

export async function disconnectWhatsApp() {
  return apiRequest('/whatsapp/disconnect', {
    method: 'POST',
    invalidate: ['/whatsapp/status'],
    errorMessage: 'Could not disconnect WhatsApp session.',
  })
}

export async function fetchWhatsAppChats({ limit = 30, cursor = null } = {}) {
  let url = `/whatsapp/chats?limit=${limit}`
  if (cursor) url += `&cursor=${encodeURIComponent(cursor)}`
  return apiRequest(url, {
    method: 'GET',
    useCache: false,
    errorMessage: 'Could not load WhatsApp conversations.',
  })
}

/** One page of messages, oldest first. `before` is the oldest message already loaded. */
export async function fetchWhatsAppMessages(chatId, limit = 50, before = null) {
  let url = `/whatsapp/chats/${encodeURIComponent(chatId)}/messages?limit=${limit}`
  if (before) {
    url += `&before=${encodeURIComponent(before.timestamp)}&before_id=${encodeURIComponent(before.id)}`
  }
  return apiRequest(url, {
    method: 'GET',
    useCache: false,
    errorMessage: 'Could not load WhatsApp messages.',
  })
}

export async function sendWhatsAppMessage({ chatId, content, media = null, replyToMessageId = null }) {
  return apiRequest('/whatsapp/send', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      chat_id: chatId,
      content,
      media,
      reply_to_message_id: replyToMessageId,
    }),
    timeoutMs: SEND_TIMEOUT_MS,
    errorMessage: 'Could not send WhatsApp message.',
  })
}

export async function retryWhatsAppMessage(chatId, messageId) {
  return apiRequest(`${messagePath(chatId, messageId)}/retry`, {
    method: 'POST',
    timeoutMs: SEND_TIMEOUT_MS,
    errorMessage: 'Could not send WhatsApp message.',
  })
}

/** Save `pinned`, `is_muted`, `is_archived` or `eve_auto_reply`. */
export async function updateWhatsAppChat(chatId, changes) {
  return apiRequest(`/whatsapp/chats/${encodeURIComponent(chatId)}`, {
    method: 'PATCH',
    body: JSON.stringify(changes),
    errorMessage: 'Could not update the chat.',
  })
}

export async function deleteWhatsAppChat(chatId) {
  return apiRequest(`/whatsapp/chats/${encodeURIComponent(chatId)}`, {
    method: 'DELETE',
    errorMessage: 'Could not delete the chat.',
  })
}

export async function markWhatsAppChatRead(chatId) {
  return apiRequest(`/whatsapp/chats/${encodeURIComponent(chatId)}/read`, {
    method: 'POST',
    errorMessage: 'Could not mark chat as read.',
  })
}

export async function fetchWhatsAppSettings() {
  return apiRequest('/whatsapp/settings', {
    method: 'GET',
    errorMessage: 'Could not load WhatsApp settings.',
  })
}

export async function updateWhatsAppSettings(settings) {
  return apiRequest('/whatsapp/settings', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(settings),
    errorMessage: 'Could not update WhatsApp settings.',
  })
}

export async function generateEveWhatsAppDraft(chatId, instruction) {
  return apiRequest('/whatsapp/eve-draft', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ chat_id: chatId, instruction }),
    errorMessage: 'Could not generate Eve draft.',
  })
}

export async function summarizeWhatsAppChat(chatId) {
  return apiRequest(`/whatsapp/chats/${encodeURIComponent(chatId)}/summarize`, {
    method: 'POST',
    errorMessage: 'Could not summarize WhatsApp chat.',
  })
}

export async function chatAboutWhatsAppSummary({ chatId, summary, messages }) {
  return apiRequest(`/whatsapp/chats/${encodeURIComponent(chatId)}/summary-chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      chat_id: chatId,
      summary,
      messages,
    }),
    errorMessage: 'Could not send follow-up to Eve.',
  })
}

export async function reactToWhatsAppMessage(chatId, messageId, emoji) {
  return apiRequest(`${messagePath(chatId, messageId)}/react`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ emoji }),
    errorMessage: 'Could not react to message.',
  })
}

export async function starWhatsAppMessage(chatId, messageId, isStarred = true) {
  return apiRequest(`${messagePath(chatId, messageId)}/star`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ is_starred: isStarred }),
    errorMessage: 'Could not star message.',
  })
}

export async function pinWhatsAppMessage(chatId, messageId, isPinned) {
  return apiRequest(`${messagePath(chatId, messageId)}/pin`, {
    method: 'POST',
    body: JSON.stringify({ is_pinned: isPinned }),
    errorMessage: 'Could not pin message.',
  })
}

export async function deleteWhatsAppMessage(chatId, messageId) {
  return apiRequest(messagePath(chatId, messageId), {
    method: 'DELETE',
    errorMessage: 'Could not delete message.',
  })
}

/** Messages Eve wants to send; none goes out before the user approves it. */
export async function fetchWhatsAppApprovals() {
  return apiRequest('/whatsapp/approvals', {
    method: 'GET',
    useCache: false,
    errorMessage: 'Could not load the messages waiting for approval.',
  })
}

export async function approveWhatsAppMessage(approvalId) {
  return apiRequest(`/whatsapp/approvals/${encodeURIComponent(approvalId)}/approve`, {
    method: 'POST',
    timeoutMs: SEND_TIMEOUT_MS,
    errorMessage: 'Could not send WhatsApp message.',
  })
}

export async function discardWhatsAppApproval(approvalId) {
  return apiRequest(`/whatsapp/approvals/${encodeURIComponent(approvalId)}`, {
    method: 'DELETE',
    errorMessage: 'Could not discard the message.',
  })
}
