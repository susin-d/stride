import { useCallback, useEffect, useRef, useState } from 'react'
import { searchWatchlistCatalog } from '../../lib/watchlistApi'

const DEBOUNCE_MS = 350
const MAX_PAGES = 50

export function useWatchlistCatalogSearch(query, { kind = 'all', genre = '', yearFrom = null, yearTo = null, minRating = null, sort = 'relevance' } = {}) {
  const [results, setResults] = useState([])
  const [loading, setLoading] = useState(false)
  const [loadingMore, setLoadingMore] = useState(false)
  const [error, setError] = useState('')
  const [loadMoreError, setLoadMoreError] = useState('')
  const [hasMore, setHasMore] = useState(false)

  const versionRef = useRef(0)
  const pageRef = useRef(1)
  const seenIdsRef = useRef(new Set())
  const loadingMoreRef = useRef(false)
  const trimmed = query.trim()
  const hasCatalogFilters = Boolean(genre || yearFrom || yearTo || minRating || sort !== 'relevance')
  const active = trimmed.length >= 2 || hasCatalogFilters

  useEffect(() => {
    if (!active) {
      versionRef.current += 1
      pageRef.current = 1
      seenIdsRef.current = new Set()
      loadingMoreRef.current = false
      setResults([])
      setLoading(false)
      setLoadingMore(false)
      setError('')
      setLoadMoreError('')
      setHasMore(false)
      return undefined
    }

    let mounted = true
    const version = ++versionRef.current
    pageRef.current = 1
    seenIdsRef.current = new Set()
    loadingMoreRef.current = false
    setLoading(true)
    setLoadingMore(false)
    setError('')
    setLoadMoreError('')
    setHasMore(false)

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
          page: 1,
        })
        if (!mounted || version !== versionRef.current) return
        seenIdsRef.current = new Set(matches.map((item) => item.id))
        setResults(matches)
        setHasMore(matches.length > 0 && pageRef.current < MAX_PAGES)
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

  const loadMore = useCallback(async () => {
    if (!active || loading || loadingMoreRef.current || !hasMore) return
    const nextPage = pageRef.current + 1
    if (nextPage > MAX_PAGES) {
      setHasMore(false)
      return
    }

    const version = versionRef.current
    loadingMoreRef.current = true
    setLoadingMore(true)
    setLoadMoreError('')

    try {
      const matches = await searchWatchlistCatalog({
        query: trimmed.length >= 2 ? trimmed : undefined,
        kind,
        genre: genre || undefined,
        yearFrom,
        yearTo,
        minRating,
        sort,
        page: nextPage,
      })
      if (version !== versionRef.current) return
      const unique = matches.filter((item) => !seenIdsRef.current.has(item.id))
      if (unique.length === 0) {
        setHasMore(false)
        return
      }
      for (const item of unique) seenIdsRef.current.add(item.id)
      pageRef.current = nextPage
      setResults((current) => [...current, ...unique])
      setHasMore(nextPage < MAX_PAGES)
    } catch (failure) {
      if (version === versionRef.current) setLoadMoreError(failure.message)
    } finally {
      if (version === versionRef.current) {
        loadingMoreRef.current = false
        setLoadingMore(false)
      }
    }
  }, [active, genre, hasMore, kind, loading, minRating, sort, trimmed, yearFrom, yearTo])

  return { results, loading, loadingMore, error, loadMoreError, hasMore, loadMore, active, hasCatalogFilters }
}
