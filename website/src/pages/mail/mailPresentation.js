export function parseSenderName(from = '') {
  const match = from.match(/^"?([^"<]+?)"?\s*</)
  return match ? match[1].trim() : from.split('@')[0] || from
}

export function formatDate(dateStr = '') {
  if (!dateStr) return ''
  try {
    const d = new Date(dateStr)
    const now = new Date()
    if (d.toDateString() === now.toDateString()) {
      return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
    }
    return d.toLocaleDateString([], { month: 'short', day: 'numeric' })
  } catch {
    return dateStr
  }
}
