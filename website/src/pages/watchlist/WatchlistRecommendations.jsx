import { useEffect, useRef, useState } from 'react'
import { Check, Plus, Sparkles, Star } from 'lucide-react'
import { Alert, EmptyState, LoadingState } from '../../components/ui'
import { WatchlistPoster } from './WatchlistPoster'

const INFINITE_SCROLL_ROOT_MARGIN = '400px 0px'

function normalizeKey(title, kind) {
  return `${kind}:${title.trim().toLowerCase().replace(/\s+/g, ' ')}`
}

export function WatchlistRecommendations({
  items,
  savedItems,
  loading,
  loadingMore = false,
  error,
  loadMoreError = '',
  hasMore = false,
  onLoadMore,
  onRetry,
  onAdd,
  onSelect,
  loadingLabel = 'Finding recommendations for you',
  emptyTitle = 'No recommendations yet',
  emptyDescription = 'Add a few movies or series to your watchlist and refresh to get personalized picks.',
  ariaLabel = 'Recommended movies and series',
}) {
  const [addingId, setAddingId] = useState(null)
  const [addError, setAddError] = useState('')
  const sentinelRef = useRef(null)
  const savedKeys = new Set(savedItems.map((item) => normalizeKey(item.title, item.kind)))

  useEffect(() => {
    const node = sentinelRef.current
    if (!node || !hasMore || loading || loadingMore || loadMoreError || typeof onLoadMore !== 'function') {
      return undefined
    }
    if (typeof IntersectionObserver === 'undefined') return undefined

    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((entry) => entry.isIntersecting)) onLoadMore()
      },
      { root: null, rootMargin: INFINITE_SCROLL_ROOT_MARGIN, threshold: 0 },
    )
    observer.observe(node)
    return () => observer.disconnect()
  }, [hasMore, loading, loadingMore, loadMoreError, onLoadMore])

  const handleAdd = async (rec) => {
    if (addingId) return
    setAddingId(rec.id)
    setAddError('')
    try {
      await onAdd({
        title: rec.title,
        kind: rec.kind,
        poster_url: rec.poster_url,
        watched: false,
      })
    } catch (failure) {
      setAddError(failure.message)
    } finally {
      setAddingId(null)
    }
  }

  return (
    <div className="watchlist-recs">
      {error && (
        <Alert variant="error">
          {error}{' '}
          {onRetry && <button type="button" className="secondary-button" onClick={onRetry}>Try again</button>}
        </Alert>
      )}
      {addError && <Alert variant="error">{addError}</Alert>}
      {loading && <LoadingState label={loadingLabel} bar />}
      {!loading && items.length > 0 && (
        <>
          <ul className="watchlist-grid" aria-label={ariaLabel}>
            {items.map((rec) => {
              const isSaved = savedKeys.has(normalizeKey(rec.title, rec.kind))
              const isAdding = addingId === rec.id
              return (
                <li key={rec.id} className="watchlist-card watchlist-rec-card">
                  <button
                    type="button"
                    className="watchlist-rec-trigger"
                    aria-label={`View details for ${rec.title}`}
                    onClick={() => onSelect?.(rec)}
                  >
                    <WatchlistPoster key={rec.poster_url} url={rec.poster_url} kind={rec.kind} />
                    <div className="watchlist-rec-body">
                      <span className="watchlist-card-title">{rec.title}</span>
                      <div className="watchlist-rec-meta">
                        <span>{rec.kind === 'movie' ? 'Movie' : 'Series'}</span>
                        {rec.year && <span>· {rec.year}</span>}
                        {rec.rating != null && (
                          <span className="watchlist-rec-rating" aria-label={`Rated ${rec.rating} out of 10`}>
                            <Star size={12} aria-hidden="true" /> {rec.rating.toFixed(1)}
                          </span>
                        )}
                      </div>
                      {rec.reason && <p className="watchlist-rec-reason">{rec.reason}</p>}
                      {rec.overview && <p className="watchlist-rec-overview">{rec.overview}</p>}
                    </div>
                  </button>
                  <div className="watchlist-rec-actions">
                    <button
                      type="button"
                      className={isSaved ? 'secondary-button' : 'primary-button'}
                      disabled={isSaved || Boolean(addingId)}
                      onClick={() => handleAdd(rec)}
                    >
                      {isSaved ? (
                        <>
                          <Check size={14} aria-hidden="true" /> In watchlist
                        </>
                      ) : (
                        <>
                          <Plus size={14} aria-hidden="true" /> {isAdding ? 'Adding…' : 'Add to watchlist'}
                        </>
                      )}
                    </button>
                  </div>
                </li>
              )
            })}
          </ul>
          {loadMoreError && (
            <Alert variant="error">
              {loadMoreError}{' '}
              {onLoadMore && <button type="button" className="secondary-button" onClick={onLoadMore}>Try again</button>}
            </Alert>
          )}
          {loadingMore && <LoadingState label="Loading more titles" bar />}
          {hasMore && !loadMoreError && <div ref={sentinelRef} className="watchlist-infinite-sentinel" aria-hidden="true" />}
          <footer className="watchlist-catalog-credits" aria-label="Credits">
            <a href="https://www.themoviedb.org/" target="_blank" rel="noreferrer">
              <img src="/tmdb-logo.svg" alt="TMDB" width="56" />
            </a>
            <small>Powered by TMDB. This product uses the TMDB API but is not endorsed or certified by TMDB.</small>
          </footer>
        </>
      )}
      {!loading && !error && items.length === 0 && (
        <EmptyState icon={Sparkles} title={emptyTitle} description={emptyDescription} />
      )}
    </div>
  )
}
