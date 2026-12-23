/** Scroll hook — single responsibility: feed scroll position and loading older messages. */
import { useCallback, useEffect, useLayoutEffect, useRef } from 'react'

const LOAD_OLDER_WITHIN_PX = 150
const NEAR_END_PX = 120

/** The conversation is mounted anew for every chat, so the refs start fresh each time. */
export function useConversationScroll({
  displayedMessages,
  isSearchOpen,
  isLoadingMore,
  hasMoreMessages,
  onLoadMoreMessages,
  messagesEndRef,
  messagesFeedRef,
}) {
  const isNearEndRef = useRef(true)
  const lastMessageIdRef = useRef(null)
  const heightBeforeOlderRef = useRef(null)

  const newest = displayedMessages[displayedMessages.length - 1]

  // Follow new messages, but leave the user alone while they read older ones.
  useEffect(() => {
    if (!newest || isSearchOpen || newest.id === lastMessageIdRef.current) return
    const isFirstLoad = lastMessageIdRef.current === null
    lastMessageIdRef.current = newest.id
    if (!isFirstLoad && !isNearEndRef.current && !newest.is_from_me) return
    isNearEndRef.current = true
    messagesEndRef.current?.scrollIntoView({ behavior: isFirstLoad ? 'auto' : 'smooth', block: 'nearest' })
  }, [newest, isSearchOpen, messagesEndRef])

  // Keep the same message in view when older ones are added above it.
  useLayoutEffect(() => {
    if (isLoadingMore || heightBeforeOlderRef.current === null) return
    const feed = messagesFeedRef.current
    feed.scrollTop += feed.scrollHeight - heightBeforeOlderRef.current
    heightBeforeOlderRef.current = null
  }, [isLoadingMore, messagesFeedRef])

  const loadOlder = useCallback(() => {
    if (!hasMoreMessages || isLoadingMore || heightBeforeOlderRef.current !== null) return
    heightBeforeOlderRef.current = messagesFeedRef.current.scrollHeight
    onLoadMoreMessages()
  }, [hasMoreMessages, isLoadingMore, messagesFeedRef, onLoadMoreMessages])

  const handleFeedScroll = useCallback(
    (event) => {
      const { scrollTop, scrollHeight, clientHeight } = event.currentTarget
      isNearEndRef.current = scrollHeight - scrollTop - clientHeight < NEAR_END_PX
      if (scrollTop < LOAD_OLDER_WITHIN_PX) loadOlder()
    },
    [loadOlder],
  )

  // Photos get their height when they load, which would push the newest message out of view.
  const handleContentLoad = useCallback(() => {
    const feed = messagesFeedRef.current
    if (isNearEndRef.current && feed) feed.scrollTop = feed.scrollHeight
  }, [messagesFeedRef])

  return { handleFeedScroll, handleContentLoad, loadOlder }
}
