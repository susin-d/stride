import { useCallback, useEffect, useRef, useState } from 'react'
import { loadWatchlistRecommendations } from '../../lib/watchlistApi'

const MAX_PAGES = 50

function createSeed() {
  return Math.floor(Math.random() * 100000) + 1
}

export function useWatchlistRecommendations({ enabled, kind }) {
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(false)
  const [loadingMore, setLoadingMore] = useState(false)
  const [error, setError] = useState('')
  const [loadMoreError, setLoadMoreError] = useState('')
  const [hasMore, setHasMore] = useState(false)
  const [reload, setReload] = useState(0)

  const versionRef = useRef(0)
  const pageRef = useRef(1)
  const seedRef = useRef(createSeed())
  const seenIdsRef = useRef(new Set())
  const loadingMoreRef = useRef(false)

  useEffect(() => {
    if (!enabled) return undefined
    let active = true
    const version = ++versionRef.current
    const seed = createSeed()
    seedRef.current = seed
    pageRef.current = 1
    seenIdsRef.current = new Set()
    loadingMoreRef.current = false
    setLoading(true)
    setLoadingMore(false)
    setError('')
    setLoadMoreError('')
    setHasMore(false)

    const fetchRecommendations = async () => {
      try {
        const loaded = await loadWatchlistRecommendations({ kind, page: 1, seed })
        if (!active || version !== versionRef.current) return
        seenIdsRef.current = new Set(loaded.map((item) => item.id))
        setItems(loaded)
        setHasMore(loaded.length > 0 && pageRef.current < MAX_PAGES)
      } catch (failure) {
        if (active && version === versionRef.current) setError(failure.message)
      } finally {
        if (active && version === versionRef.current) setLoading(false)
      }
    }

    void fetchRecommendations()
    return () => {
      active = false
    }
  }, [enabled, kind, reload])

  const loadMore = useCallback(async () => {
    if (!enabled || loading || loadingMoreRef.current || !hasMore) return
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
      const loaded = await loadWatchlistRecommendations({
        kind,
        page: nextPage,
        seed: seedRef.current,
      })
      if (version !== versionRef.current) return
      const unique = loaded.filter((item) => !seenIdsRef.current.has(item.id))
      if (unique.length === 0) {
        setHasMore(false)
        return
      }
      for (const item of unique) seenIdsRef.current.add(item.id)
      pageRef.current = nextPage
      setItems((current) => [...current, ...unique])
      setHasMore(nextPage < MAX_PAGES)
    } catch (failure) {
      if (version === versionRef.current) setLoadMoreError(failure.message)
    } finally {
      if (version === versionRef.current) {
        loadingMoreRef.current = false
        setLoadingMore(false)
      }
    }
  }, [enabled, hasMore, kind, loading])

  return {
    items,
    loading,
    loadingMore,
    error,
    loadMoreError,
    hasMore,
    loadMore,
    refresh: () => setReload((current) => current + 1),
  }
}
