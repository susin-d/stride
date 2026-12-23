/** WhatsApp attachments: loaded only when shown, and kept for as long as they are likely to be shown again. */
import { getStoredAuthToken } from './authStorage'
import { API_URL, fetchWithTimeout } from './request'

const MAX_CACHED_FILES = 60
const FILE_TIMEOUT_MS = 60_000

/** `${chatId}/${messageId}` → { promise, url }, least recently used first. */
const files = new Map()

function fileKey(chatId, messageId) {
  return `${chatId}/${messageId}`
}

async function fetchFile(chatId, messageId) {
  const url = `${API_URL}/whatsapp/chats/${encodeURIComponent(chatId)}/messages/${encodeURIComponent(messageId)}/media`
  // Not apiRequest: the answer is a file, not JSON.
  const response = await fetchWithTimeout(
    url,
    { headers: { Authorization: `Bearer ${getStoredAuthToken()}` } },
    FILE_TIMEOUT_MS,
  )
  if (!response.ok) throw new Error('This attachment is not available.')
  return URL.createObjectURL(await response.blob())
}

function dropOldest() {
  while (files.size > MAX_CACHED_FILES) {
    const [key, entry] = files.entries().next().value
    files.delete(key)
    if (entry.url) URL.revokeObjectURL(entry.url)
  }
}

/** The file's object URL if it is already loaded. */
export function peekWhatsAppMedia(chatId, messageId) {
  return files.get(fileKey(chatId, messageId))?.url || null
}

/** Load a message's file and return its object URL. */
export function loadWhatsAppMedia(chatId, messageId) {
  const key = fileKey(chatId, messageId)
  const known = files.get(key)
  if (known) {
    files.delete(key)
    files.set(key, known)
    return known.promise
  }
  const entry = { url: null }
  entry.promise = fetchFile(chatId, messageId).then(
    (url) => {
      entry.url = url
      dropOldest()
      return url
    },
    (error) => {
      files.delete(key)
      throw error
    },
  )
  files.set(key, entry)
  return entry.promise
}
