import { useEffect, useRef, useState } from 'react'
import { searchWatchlistCatalog } from '../../lib/watchlistApi'

const DEBOUNCE_MS = 350

export function useWatchlistCatalogSearch(query, kind) {
  const [results, setResults] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const versionRef = useRef(0)
  const trimmed = query.trim()

  useEffect(() => {
    if (trimmed.length < 2) {
      versionRef.current += 1
      setResults([])
      setLoading(false)
      setError('')
      return undefined
    }

    let active = true
    const version = ++versionRef.current
    setLoading(true)
    setError('')

    const timer = window.setTimeout(async () => {
      try {
        const matches = await searchWatchlistCatalog(trimmed)
        if (!active || version !== versionRef.current) return
        setResults(matches)
      } catch (failure) {
        if (active && version === versionRef.current) {
          setResults([])
          setError(failure.message)
        }
      } finally {
        if (active && version === versionRef.current) setLoading(false)
      }
    }, DEBOUNCE_MS)

    return () => {
      active = false
      window.clearTimeout(timer)
    }
  }, [trimmed])

  const filtered = kind === 'all' ? results : results.filter((item) => item.kind === kind)
  return { results: filtered, loading, error, active: trimmed.length >= 2 }
}
