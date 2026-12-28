import '../styles/pages/watchlist.css'
import '../styles/pages/watchlist-detail.css'
import { useEffect, useState } from 'react'
import { Check, Clock, ExternalLink, Film, Pencil, Play, Plus, Star, Trash2, Tv } from 'lucide-react'
import { Alert, Badge, ConfirmDialog, EmptyState, LoadingState, PageTemplate } from '../components/ui'
import { loadWatchlistDetails } from '../lib/watchlistApi'
import { WatchlistDetailSections } from './watchlist/WatchlistDetailSections'
import { WatchlistEpisodeMilestone } from './watchlist/WatchlistEpisodeMilestone'
import { WatchlistForm } from './watchlist/WatchlistForm'
import { WatchlistPoster } from './watchlist/WatchlistPoster'
import { useWatchlist } from './watchlist/useWatchlist'

const TMDB_ID_PATTERN = /^(movie|tv):[1-9]\d*$/

function normalizeKey(title, kind) {
  return `${kind}:${title.trim().toLowerCase().replace(/\s+/g, ' ')}`
}

function formatRuntime(minutes) {
  if (!minutes || minutes <= 0) return null
  const hours = Math.floor(minutes / 60)
  const mins = minutes % 60
  if (!hours) return `${mins}m`
  if (!mins) return `${hours}h`
  return `${hours}h ${mins}m`
}

function formatReleaseDate(dateStr) {
  if (!dateStr) return null
  const parsed = new Date(`${dateStr}T00:00:00`)
  if (Number.isNaN(parsed.getTime())) return dateStr
  return parsed.toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' })
}

export function WatchlistDetailPage({ watchlistId, onBack, onOpenTitle, onOpenEntity }) {
  const { items, loading: listLoading, save, remove } = useWatchlist()
  const [details, setDetails] = useState(null)
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState('')
  const [busyAction, setBusyAction] = useState('')
  const [actionError, setActionError] = useState('')
  const [editing, setEditing] = useState(null)
  const [removing, setRemoving] = useState(null)

  const isCatalogId = typeof watchlistId === 'string' && TMDB_ID_PATTERN.test(watchlistId)
  const savedById = !isCatalogId ? items.find((entry) => entry.id === watchlistId) ?? null : null
  const savedItem = savedById
    ?? (details
      ? items.find((entry) => normalizeKey(entry.title, entry.kind) === normalizeKey(details.title, details.kind)) ?? null
      : null)

  const savedTitle = savedById?.title ?? null
  const savedKind = savedById?.kind ?? null

  useEffect(() => {
    if (!watchlistId) {
      setLoading(false)
      return undefined
    }
    if (!isCatalogId) {
      if (listLoading) return undefined
      if (!savedTitle || !savedKind) {
        setDetails(null)
        setLoading(false)
        return undefined
      }
    }

    let active = true
    setDetails(null)
    setLoading(true)
    setLoadError('')
    setActionError('')

    loadWatchlistDetails(
      isCatalogId
        ? { tmdbId: watchlistId }
        : { title: savedTitle, kind: savedKind },
    )
      .then((data) => {
        if (active) setDetails(data)
      })
      .catch((failure) => {
        if (active) setLoadError(failure.message)
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    return () => {
      active = false
    }
  }, [watchlistId, isCatalogId, listLoading, savedTitle, savedKind])

  const notFound = !isCatalogId && !listLoading && !savedById && !details
  const title = details?.title ?? savedById?.title ?? 'Title details'
  const kind = details?.kind ?? savedById?.kind ?? (watchlistId?.startsWith('tv:') ? 'series' : 'movie')
  const isMovie = kind === 'movie'
  const posterUrl = details?.poster_url ?? savedById?.poster_url ?? null
  const rating = details?.rating ?? null
  const overview = details?.overview ?? null
  const year = details?.year ?? null
  const runtimeLabel = isMovie
    ? formatRuntime(details?.runtime_minutes)
    : formatRuntime(details?.episode_runtime_minutes)
  const seasonsLabel = !isMovie && details?.seasons_count
    ? `${details.seasons_count} ${details.seasons_count === 1 ? 'season' : 'seasons'}`
    : null
  const episodesLabel = !isMovie && details?.episodes_count
    ? `${details.episodes_count} ${details.episodes_count === 1 ? 'episode' : 'episodes'}`
    : null
  const formattedDate = formatReleaseDate(details?.release_date)

  const handleAdd = async () => {
    if (busyAction || !details) return
    setBusyAction('add')
    setActionError('')
    try {
      await save(null, {
        title: details.title,
        kind: details.kind,
        poster_url: details.poster_url ?? null,
        watched: false,
        episodes_watched: 0,
        total_episodes: details.episodes_count ?? null,
      })
    } catch (failure) {
      setActionError(failure.message)
    } finally {
      setBusyAction('')
    }
  }

  const handleToggleWatched = async () => {
    if (busyAction || !savedItem) return
    setBusyAction('watched')
    setActionError('')
    const nextWatched = !savedItem.watched
    const total = details?.episodes_count ?? savedItem.total_episodes ?? null
    const nextEpisodes = !isMovie && nextWatched && total
      ? total
      : (savedItem.episodes_watched ?? 0)
    try {
      await save(savedItem.id, {
        title: savedItem.title,
        kind: savedItem.kind,
        poster_url: savedItem.poster_url ?? null,
        watched: nextWatched,
        episodes_watched: nextEpisodes,
        total_episodes: total,
      })
    } catch (failure) {
      setActionError(failure.message)
    } finally {
      setBusyAction('')
    }
  }

  const handleUpdateEpisodes = async (nextEpisodes, effectiveTotal) => {
    if (busyAction) return
    setBusyAction('episodes')
    setActionError('')
    const watched = effectiveTotal ? nextEpisodes >= effectiveTotal : Boolean(savedItem?.watched)
    try {
      await save(savedItem?.id ?? null, {
        title: savedItem?.title ?? details?.title ?? title,
        kind: 'series',
        poster_url: savedItem?.poster_url ?? details?.poster_url ?? posterUrl ?? null,
        watched,
        episodes_watched: nextEpisodes,
        total_episodes: effectiveTotal ?? null,
      })
    } catch (failure) {
      setActionError(failure.message)
    } finally {
      setBusyAction('')
    }
  }

  const confirmRemoval = async () => {
    const removedId = removing.id
    await remove(removedId)
    setRemoving(null)
    if (!isCatalogId && removedId === watchlistId) {
      onBack()
    }
  }

  return (
    <PageTemplate
      onBack={onBack}
      backLabel="Back to watchlist"
      title={title}
      description={details?.tagline || undefined}
      notices={(
        <>
          {actionError && <Alert variant="error">{actionError}</Alert>}
          {!loading && loadError && <Alert variant="info">{loadError}</Alert>}
        </>
      )}
      overlays={(
        <>
          {editing && <WatchlistForm item={editing} onSave={save} onClose={() => setEditing(null)} />}
          <ConfirmDialog
            isOpen={Boolean(removing)}
            title="Remove title?"
            message={`Remove “${removing?.title}” from your watchlist?`}
            confirmLabel="Remove title"
            onConfirm={confirmRemoval}
            onCancel={() => setRemoving(null)}
          />
        </>
      )}
    >
      {notFound ? (
        <EmptyState
          icon={Film}
          title="Title not found"
          description="This title may have been removed from your watchlist."
          action={<button type="button" className="primary-button" onClick={onBack}>Back to watchlist</button>}
        />
      ) : (
        <div className="watchlist-detail-page">
          {loading && !details && <LoadingState label="Loading full details" bar />}

          {details?.backdrop_url && (
            <div className="watchlist-detail-backdrop">
              <img src={details.backdrop_url} alt="" />
            </div>
          )}

          {(details || savedById) && (
            <div className="watchlist-detail-hero">
              <div className="watchlist-detail-poster">
                <WatchlistPoster key={posterUrl} url={posterUrl} kind={kind} />
              </div>

              <div className="watchlist-detail-summary">
                <div className="watchlist-detail-meta">
                  <span className="watchlist-detail-meta-item">
                    {isMovie ? <Film size={15} aria-hidden="true" /> : <Tv size={15} aria-hidden="true" />}
                    {isMovie ? 'Movie' : 'Series'}
                  </span>
                  {details?.certification && (
                    <span className="watchlist-detail-cert">{details.certification}</span>
                  )}
                  {(formattedDate || year) && <span>{formattedDate || year}</span>}
                  {runtimeLabel && (
                    <span className="watchlist-detail-meta-item">
                      <Clock size={15} aria-hidden="true" />
                      {isMovie ? runtimeLabel : `${runtimeLabel} / ep`}
                    </span>
                  )}
                  {seasonsLabel && <span>{seasonsLabel}</span>}
                  {episodesLabel && <span>{episodesLabel}</span>}
                  {details?.status && <span>{details.status}</span>}
                  {details?.original_language && <span>{details.original_language}</span>}
                </div>

                {rating != null && (
                  <div className="watchlist-detail-rating" aria-label={`Rated ${rating} out of 10`}>
                    <Star size={16} aria-hidden="true" />
                    <strong>{rating.toFixed(1)}</strong>
                    <span>/ 10</span>
                    {details?.vote_count && (
                      <span className="watchlist-detail-votes">
                        ({details.vote_count.toLocaleString()} votes)
                      </span>
                    )}
                  </div>
                )}

                {details?.genres?.length > 0 && (
                  <ul className="watchlist-detail-genres" aria-label="Genres">
                    {details.genres.map((genre) => (
                      <li key={genre}>
                        <Badge variant="default">{genre}</Badge>
                      </li>
                    ))}
                  </ul>
                )}

                {overview && (
                  <p className="watchlist-detail-overview">{overview}</p>
                )}

                <div className="watchlist-detail-actions">
                  {savedItem ? (
                    <>
                      <button
                        type="button"
                        className={savedItem.watched ? 'secondary-button' : 'primary-button'}
                        disabled={Boolean(busyAction)}
                        onClick={handleToggleWatched}
                      >
                        <Check size={15} aria-hidden="true" />
                        {busyAction === 'watched'
                          ? 'Updating…'
                          : savedItem.watched
                            ? 'Watched'
                            : 'Mark as watched'}
                      </button>
                      <button
                        type="button"
                        className="secondary-button"
                        disabled={Boolean(busyAction)}
                        onClick={() => setEditing(savedItem)}
                      >
                        <Pencil size={14} aria-hidden="true" /> Edit
                      </button>
                      <button
                        type="button"
                        className="danger-button"
                        disabled={Boolean(busyAction)}
                        onClick={() => setRemoving(savedItem)}
                      >
                        <Trash2 size={14} aria-hidden="true" /> Remove
                      </button>
                    </>
                  ) : details && (
                    <button
                      type="button"
                      className="primary-button"
                      disabled={Boolean(busyAction)}
                      onClick={handleAdd}
                    >
                      <Plus size={15} aria-hidden="true" />
                      {busyAction === 'add' ? 'Adding…' : 'Add to watchlist'}
                    </button>
                  )}

                  {details?.trailer_url && (
                    <a
                      className="secondary-button"
                      href={details.trailer_url}
                      target="_blank"
                      rel="noreferrer"
                    >
                      <Play size={14} aria-hidden="true" /> Trailer
                    </a>
                  )}

                  {details?.tmdb_url && (
                    <a
                      className="secondary-button"
                      href={details.tmdb_url}
                      target="_blank"
                      rel="noreferrer"
                    >
                      <ExternalLink size={14} aria-hidden="true" /> TMDB
                    </a>
                  )}
                </div>
              </div>
            </div>
          )}

          {!isMovie && (details || savedById) && (
            <WatchlistEpisodeMilestone
              savedItem={savedItem}
              totalEpisodes={details?.episodes_count ?? savedItem?.total_episodes ?? null}
              seasons={details?.seasons ?? []}
              busy={Boolean(busyAction)}
              onUpdateEpisodes={handleUpdateEpisodes}
            />
          )}

          <WatchlistDetailSections
            key={details?.id ?? watchlistId}
            details={details}
            isMovie={isMovie}
            onSelectRelated={(related) => onOpenTitle(related.id)}
            onOpenEntity={onOpenEntity}
          />

          {details && (
            <footer className="watchlist-catalog-credits" aria-label="Credits">
              <a href="https://www.themoviedb.org/" target="_blank" rel="noreferrer">
                <img src="/tmdb-logo.svg" alt="TMDB" width="56" />
              </a>
              <small>Powered by TMDB. Watch availability via JustWatch. Not endorsed or certified by TMDB.</small>
            </footer>
          )}
        </div>
      )}
    </PageTemplate>
  )
}
