import { useEffect, useRef, useState } from 'react'
import { loadWatchlistRecommendations } from '../../lib/watchlistApi'

export function useWatchlistRecommendations({ enabled, kind }) {
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [reload, setReload] = useState(0)
  const versionRef = useRef(0)

  useEffect(() => {
    if (!enabled) return undefined
    let active = true
    const version = ++versionRef.current
    setLoading(true)
    setError('')

    const fetchRecommendations = async () => {
      try {
        const loaded = await loadWatchlistRecommendations(kind)
        if (!active || version !== versionRef.current) return
        setItems(loaded)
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

  return {
    items,
    loading,
    error,
    refresh: () => setReload((current) => current + 1),
  }
}
