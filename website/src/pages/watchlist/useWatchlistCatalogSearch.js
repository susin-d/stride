import { useEffect, useRef, useState } from 'react'
import { searchWatchlistCatalog } from '../../lib/watchlistApi'

const DEBOUNCE_MS = 350

export function useWatchlistCatalogSearch(query, { kind = 'all', genre = '', yearFrom = null, yearTo = null, minRating = null, sort = 'relevance' } = {}) {
  const [results, setResults] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const versionRef = useRef(0)
  const trimmed = query.trim()
  const hasCatalogFilters = Boolean(genre || yearFrom || yearTo || minRating || sort !== 'relevance')
  const active = trimmed.length >= 2 || hasCatalogFilters

  useEffect(() => {
    if (!active) {
      versionRef.current += 1
      setResults([])
      setLoading(false)
      setError('')
      return undefined
    }

    let mounted = true
    const version = ++versionRef.current
    setLoading(true)
    setError('')

    const delay = trimmed.length >= 2 ? DEBOUNCE_MS : 120
    const timer = window.setTimeout(async () => {
      try {
        const matches = await searchWatchlistCatalog({
          query: trimmed.length >= 2 ? trimmed : undefined,
          kind,
          genre: genre || undefined,
          yearFrom,
          yearTo,
          minRating,
          sort,
        })
        if (!mounted || version !== versionRef.current) return
        setResults(matches)
      } catch (failure) {
        if (mounted && version === versionRef.current) {
          setResults([])
          setError(failure.message)
        }
      } finally {
        if (mounted && version === versionRef.current) setLoading(false)
      }
    }, delay)

    return () => {
      mounted = false
      window.clearTimeout(timer)
    }
  }, [active, trimmed, kind, genre, yearFrom, yearTo, minRating, sort])

  return { results, loading, error, active, hasCatalogFilters }
}
