/** Chat list hook — single responsibility: load, page and select WhatsApp chats. */
import { useCallback, useEffect, useRef, useState } from 'react'
import { fetchWhatsAppChats } from '../../lib'
import { addChatPage, mergeFirstChatPage } from './whatsappState'

// Matches the breakpoint in whatsapp-shell.css where the list and the chat take turns.
const PHONE_QUERY = '(max-width: 768px)'

export function useWhatsAppChats() {
  const [chats, setChats] = useState([])
  const [isLoaded, setIsLoaded] = useState(false)
  const [nextCursor, setNextCursor] = useState(null)
  const [isLoadingMore, setIsLoadingMore] = useState(false)
  const [selectedChatId, setSelectedChatId] = useState(null)
  const hasExtraPagesRef = useRef(false)
  const loadRef = useRef({ running: false, again: false })
  const selectedChatIdRef = useRef(null)
  selectedChatIdRef.current = selectedChatId
  const chatsRef = useRef(chats)
  chatsRef.current = chats

  /** Refresh the first page. A burst of calls becomes one request now and one after it. */
  const loadChats = useCallback(async () => {
    const load = loadRef.current
    load.again = true
    if (load.running) return
    load.running = true
    try {
      while (load.again) {
        load.again = false
        const page = await fetchWhatsAppChats()
        setChats((prev) => mergeFirstChatPage(prev, page))
        if (!hasExtraPagesRef.current) setNextCursor(page.next_cursor || null)
      }
    } catch (error) {
      console.error('Could not load WhatsApp chats:', error)
    } finally {
      load.running = false
      setIsLoaded(true)
    }
  }, [])

  const loadMoreChats = useCallback(async () => {
    if (!nextCursor || isLoadingMore) return
    setIsLoadingMore(true)
    try {
      const page = await fetchWhatsAppChats({ cursor: nextCursor })
      hasExtraPagesRef.current = true
      setChats((prev) => addChatPage(prev, page))
      setNextCursor(page.next_cursor || null)
    } catch (error) {
      console.error('Could not load more WhatsApp chats:', error)
      // Stop asking until the next refresh, which starts again after the first page.
      hasExtraPagesRef.current = false
      setNextCursor(null)
    } finally {
      setIsLoadingMore(false)
    }
  }, [nextCursor, isLoadingMore])

  // Open the first chat, except on a phone, where that would hide the list.
  useEffect(() => {
    if (!isLoaded || chats.some((chat) => chat.id === selectedChatId)) return
    const first = window.matchMedia(PHONE_QUERY).matches ? null : chats.find((chat) => !chat.is_archived)
    setSelectedChatId(first?.id ?? null)
  }, [chats, isLoaded, selectedChatId])

  return {
    chats,
    chatsRef,
    setChats,
    isLoaded,
    loadChats,
    loadMoreChats,
    hasMoreChats: Boolean(nextCursor),
    isLoadingMoreChats: isLoadingMore,
    selectedChatId,
    selectedChatIdRef,
    setSelectedChatId,
  }
}
