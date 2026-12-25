import { useCallback, useEffect, useRef, useState } from 'react'

/**
 * Messages that wait for Eve's current reply. They are sent one after the other;
 * after a stop or an error the queue waits until the user sends something.
 */
export function useEveQueue({ isBusy, send }) {
  const [queue, setQueue] = useState([])
  const [isPaused, setIsPaused] = useState(false)
  const sendRef = useRef(send)
  useEffect(() => { sendRef.current = send })

  const enqueue = useCallback((content, attachments = []) => {
    setQueue((current) => [...current, { id: crypto.randomUUID(), content, attachments }])
  }, [])

  const remove = useCallback((id) => {
    setQueue((current) => current.filter((item) => item.id !== id))
  }, [])

  const reset = useCallback(() => {
    setQueue([])
    setIsPaused(false)
  }, [])

  const pause = useCallback(() => setIsPaused(true), [])
  const resume = useCallback(() => setIsPaused(false), [])

  const next = queue[0]
  useEffect(() => {
    if (isBusy || isPaused || !next) return
    remove(next.id)
    sendRef.current(next.content, next.attachments)
  }, [isBusy, isPaused, next, remove])

  return { queue, isPaused, enqueue, remove, reset, pause, resume }
}
