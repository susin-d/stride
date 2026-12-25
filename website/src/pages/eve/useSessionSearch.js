import { useEffect, useState } from 'react'
import { searchEveSessions } from '../../lib/eveApi'

const TYPING_PAUSE_MS = 250
const MIN_CHARS = 2

/** Chats with the query in their title or any message; `sessions` while the query is too short. */
export function useSessionSearch(query, sessions) {
  const [found, setFound] = useState({ text: '', sessions: [], error: '' })
  const text = query.trim()
  const isSearching = text.length >= MIN_CHARS

  // Searched again when the list changes, for example after a chat was renamed
  useEffect(() => {
    if (!isSearching) return undefined
    let isCurrent = true
    const timer = window.setTimeout(() => {
      searchEveSessions(text)
        .then((results) => { if (isCurrent) setFound({ text, sessions: results, error: '' }) })
        .catch((error) => { if (isCurrent) setFound({ text, sessions: [], error: error.message }) })
    }, TYPING_PAUSE_MS)
    return () => {
      isCurrent = false
      window.clearTimeout(timer)
    }
  }, [isSearching, text, sessions])

  if (!isSearching) return { results: sessions, isLoading: false, error: '' }
  return { results: found.sessions, isLoading: found.text !== text, error: found.error }
}
