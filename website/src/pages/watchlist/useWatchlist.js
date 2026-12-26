import { useEffect, useRef, useState } from 'react'
import { loadWatchlist, removeWatchlistItem, saveWatchlistItem } from '../../lib/watchlistApi'

export function useWatchlist() {
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [reload, setReload] = useState(0)
  const readVersion = useRef(0)

  useEffect(() => {
    let active = true
    const refresh = async () => {
      const version = ++readVersion.current
      try {
        const loaded = await loadWatchlist()
        if (!active || version !== readVersion.current) return
        setItems(loaded)
        setError('')
      } catch (failure) {
        if (active && version === readVersion.current) setError(failure.message)
      } finally {
        if (active && version === readVersion.current) setLoading(false)
      }
    }
    const sync = (event) => {
      if (event.detail?.scope === 'watchlist') void refresh()
    }
    void refresh()
    window.addEventListener('stride:sync-invalidate', sync)
    return () => {
      active = false
      window.removeEventListener('stride:sync-invalidate', sync)
    }
  }, [reload])

  return {
    items,
    loading,
    error,
    retry: () => {
      setLoading(true)
      setError('')
      setReload((current) => current + 1)
    },
    save: async (id, entry) => {
      const saved = await saveWatchlistItem(id, entry)
      readVersion.current += 1
      setItems((current) => current.some((item) => item.id === saved.id)
        ? current.map((item) => item.id === saved.id ? saved : item)
        : [saved, ...current])
    },
    remove: async (id) => {
      await removeWatchlistItem(id)
      readVersion.current += 1
      setItems((current) => current.filter((item) => item.id !== id))
    },
  }
}
