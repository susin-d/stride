import { useCallback, useEffect, useRef, useState } from 'react'

const CONFIRMATION_MS = 1800

/** Copies text and says for a moment whether it worked: 'idle', 'copied' or 'failed'. */
export function useCopyText() {
  const [status, setStatus] = useState('idle')
  const timerRef = useRef(null)
  useEffect(() => () => window.clearTimeout(timerRef.current), [])

  const copy = useCallback(async (text) => {
    try {
      await navigator.clipboard.writeText(text)
      setStatus('copied')
    } catch (error) {
      console.error('Could not copy:', error)
      setStatus('failed')
    }
    window.clearTimeout(timerRef.current)
    timerRef.current = window.setTimeout(() => setStatus('idle'), CONFIRMATION_MS)
  }, [])

  return { status, copy }
}
