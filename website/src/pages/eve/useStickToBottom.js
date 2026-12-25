import { useCallback, useEffect, useRef, useState } from 'react'

const NEAR_BOTTOM_PX = 80

/** Keeps a scrolling list at its end while it grows, unless the user scrolled up to read. */
export function useStickToBottom({ isEnabled = true } = {}) {
  const scrollRef = useRef(null)
  const contentRef = useRef(null)
  const isPinnedRef = useRef(true)
  const lastTopRef = useRef(0)
  const [isAtBottom, setIsAtBottom] = useState(true)

  const scrollToBottom = useCallback(() => {
    const list = scrollRef.current
    if (!list) return
    isPinnedRef.current = true
    setIsAtBottom(true)
    list.scrollTo({ top: list.scrollHeight, behavior: 'instant' })
  }, [])

  useEffect(() => {
    if (!isEnabled) return undefined
    // Also covers images and code that change their height after they were drawn
    const observer = new ResizeObserver(() => {
      if (isPinnedRef.current) scrollToBottom()
    })
    observer.observe(contentRef.current)
    observer.observe(scrollRef.current)
    return () => observer.disconnect()
  }, [isEnabled, scrollToBottom])

  const handleScroll = () => {
    const { scrollHeight, scrollTop, clientHeight } = scrollRef.current
    const isNear = scrollHeight - scrollTop - clientHeight < NEAR_BOTTOM_PX
    // While a reply grows the end moves away by itself; only scrolling up means the user is reading
    if (isNear) isPinnedRef.current = true
    else if (scrollTop < lastTopRef.current) isPinnedRef.current = false
    lastTopRef.current = scrollTop
    setIsAtBottom(isPinnedRef.current)
  }

  return { scrollRef, contentRef, isAtBottom, handleScroll, scrollToBottom }
}
