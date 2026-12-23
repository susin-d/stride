/** Messages hook — single responsibility: load, page and refresh the open chat's messages. */
import { useCallback, useEffect, useRef, useState } from 'react'
import { fetchWhatsAppMessages, markWhatsAppChatRead } from '../../lib'
import { MESSAGE_PAGE_SIZE, addOlderPage, hasGap, mergeNewestPage, patchChat } from './whatsappState'

export function useWhatsAppMessages({ selectedChatId, selectedChatIdRef, setChats }) {
  const [messages, setMessages] = useState([])
  const [isLoading, setIsLoading] = useState(false)
  const [loadFailed, setLoadFailed] = useState(false)
  const [hasMore, setHasMore] = useState(false)
  const [isLoadingMore, setIsLoadingMore] = useState(false)
  const messagesRef = useRef(messages)
  messagesRef.current = messages
  // The oldest message as the server orders them; the next page starts there.
  const oldestRef = useRef(null)

  const markRead = useCallback(
    (chatId) => {
      setChats((prev) => patchChat(prev, chatId, { unread_count: 0 }))
      markWhatsAppChatRead(chatId).catch((error) => console.error('Could not mark the chat as read:', error))
    },
    [setChats],
  )

  /** Load the newest page and merge it, so messages that arrived meanwhile stay. */
  const refreshMessages = useCallback(async () => {
    const chatId = selectedChatIdRef.current
    if (!chatId) return
    try {
      const page = await fetchWhatsAppMessages(chatId, MESSAGE_PAGE_SIZE)
      if (selectedChatIdRef.current !== chatId) return
      if (!oldestRef.current || hasGap(messagesRef.current, page)) {
        oldestRef.current = page[0] || null
        setHasMore(page.length >= MESSAGE_PAGE_SIZE)
      }
      setMessages((prev) => mergeNewestPage(prev, page))
      setLoadFailed(false)
      if (!document.hidden) markRead(chatId)
    } catch (error) {
      if (selectedChatIdRef.current !== chatId) return
      console.error('Could not load WhatsApp messages:', error)
      setLoadFailed(true)
    } finally {
      if (selectedChatIdRef.current === chatId) setIsLoading(false)
    }
  }, [markRead, selectedChatIdRef])

  useEffect(() => {
    oldestRef.current = null
    setMessages([])
    setHasMore(false)
    setIsLoadingMore(false)
    setLoadFailed(false)
    setIsLoading(Boolean(selectedChatId))
    refreshMessages()
  }, [selectedChatId, refreshMessages])

  const loadMoreMessages = useCallback(async () => {
    const chatId = selectedChatIdRef.current
    if (!chatId || isLoadingMore || !hasMore || !oldestRef.current) return
    setIsLoadingMore(true)
    try {
      const page = await fetchWhatsAppMessages(chatId, MESSAGE_PAGE_SIZE, oldestRef.current)
      if (selectedChatIdRef.current !== chatId) return
      oldestRef.current = page[0] || oldestRef.current
      setMessages((prev) => addOlderPage(prev, page))
      setHasMore(page.length >= MESSAGE_PAGE_SIZE)
    } catch (error) {
      console.error('Could not load older WhatsApp messages:', error)
    } finally {
      if (selectedChatIdRef.current === chatId) setIsLoadingMore(false)
    }
  }, [hasMore, isLoadingMore, selectedChatIdRef])

  return {
    messages,
    setMessages,
    isLoadingMessages: isLoading,
    messagesFailed: loadFailed,
    hasMoreMessages: hasMore,
    isLoadingMore,
    loadMoreMessages,
    refreshMessages,
    markRead,
  }
}
