/** WhatsApp conversation pure helpers — single responsibility: message formatting and parsing. */

// JID suffixes WhatsApp appends to phone/LID/group identifiers.
const JID_SUFFIX_PATTERN = /@s\.whatsapp\.net|@g\.us|@lid/g

/** Strip the WhatsApp JID suffix so two identifiers compare by bare number. */
export function normalizeChatId(raw) {
  if (!raw) return ''
  return String(raw).replace(JID_SUFFIX_PATTERN, '').trim()
}

/** Whether a name is only a placeholder or a phone number, which is not shown as a name. */
export function isPlaceholderName(name) {
  return !name || name === 'Contact' || /^\+?\d{6,}$/.test(normalizeChatId(name))
}

/** A chat's name, or an empty string when only its number is known. */
export function chatDisplayName(chat) {
  if (!isPlaceholderName(chat.name) && chat.name !== chat.id) return chat.name
  return chat.is_group ? 'Group conversation' : ''
}

export function extractFirstUrl(text) {
  if (!text) return null
  const urlRegex = /(https?:\/\/[^\s]+)/g
  const match = text.match(urlRegex)
  if (!match) return null
  try {
    const parsed = new URL(match[0])
    return {
      url: match[0],
      hostname: parsed.hostname.replace(/^www\./, ''),
    }
  } catch {
    return null
  }
}

export function formatSenderName(name, senderId) {
  if (!name && !senderId) return ''
  const raw =
    name && name !== 'Contact' && name !== '1289' && !name.includes('@s.whatsapp.net') && !name.includes('@g.us') && !name.includes('@lid')
      ? name
      : senderId || ''

  if (!raw) return ''
  const clean = raw.replace(/@s\.whatsapp\.net|@g\.us|@lid/g, '').trim()
  // Hide numeric JID/phone when no display name exists
  if (/^\+?\d{6,}$/.test(clean)) {
    return ''
  }
  return clean || ''
}

export function formatMessageContent(text) {
  if (!text) return ''
  // Hide raw numeric JID mentions — they are shown as names via participant map; if no name, show nothing
  const stripped = text.replace(/@\+?\d{7,15}\b/g, '').replace(/[^\S\n]{2,}/g, ' ').trim()
  // If stripping leaves empty but original was only a mention, return empty to avoid showing bare JID
  if (!stripped && /@\+?\d/.test(text)) return ''
  return stripped || text.replace(/@(\d{7,15})/g, '').trim()
}

export function getSenderInitial(name) {
  if (!name) return '?'
  const clean = name.trim().replace(/^[@+~]/, '')
  return (clean[0] || '?').toUpperCase()
}

export function formatReactions(reactions) {
  if (!reactions || reactions.length === 0) return null
  const emojiSet = []
  let totalCount = 0
  for (const r of reactions) {
    if (r && r.emoji) {
      if (!emojiSet.includes(r.emoji)) {
        emojiSet.push(r.emoji)
      }
      totalCount += r.count || 1
    }
  }
  if (emojiSet.length === 0) return null
  return {
    emojis: emojiSet.slice(0, 3),
    totalCount,
  }
}

export function formatMessageTime(isoString) {
  if (!isoString) return ''
  try {
    return new Date(isoString).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
  } catch {
    return ''
  }
}

const MEDIA_KINDS = {
  video: { icon: '🎥', label: 'Video' },
  gif: { icon: '🎥', label: 'GIF' },
  audio: { icon: '🎵', label: 'Audio' },
  sticker: { icon: '💟', label: 'Sticker' },
}

/** Icon and name of an attachment, for places that only mention it. */
export function describeMedia(media) {
  if (media.type === 'document') return { icon: '📄', label: media.filename || 'Document' }
  return MEDIA_KINDS[media.type] || { icon: '📷', label: 'Photo' }
}

/** WhatsApp shows only these types itself; anything else has to go as a document. */
export function attachmentType(mimetype) {
  if (mimetype === 'image/jpeg' || mimetype === 'image/png') return 'image'
  if (mimetype === 'video/mp4') return 'video'
  return 'document'
}

const MIME_EXTENSIONS = [
  ['pdf', '.pdf'],
  ['png', '.png'],
  ['webp', '.webp'],
  ['jpeg', '.jpg'],
  ['jpg', '.jpg'],
]
const TYPE_EXTENSIONS = { image: '.jpg', video: '.mp4', gif: '.mp4', audio: '.ogg' }

/** A name with an extension for saving an attachment. */
export function mediaFilename(media, fallback = 'download') {
  const name = (media.filename || fallback).replace(/\.enc$/i, '')
  if (name.includes('.')) return name
  const byMime = MIME_EXTENSIONS.find(([part]) => media.mimetype?.includes(part))
  return name + (byMime?.[1] || TYPE_EXTENSIONS[media.type] || '')
}

export function formatDuration(seconds) {
  if (!Number.isFinite(seconds) || seconds < 0) return ''
  const whole = Math.round(seconds)
  return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, '0')}`
}
