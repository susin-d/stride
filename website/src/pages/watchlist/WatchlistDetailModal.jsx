import { useEffect, useState } from 'react'
import { Check, Clock, ExternalLink, Film, Pencil, Play, Plus, Star, Trash2, Tv } from 'lucide-react'
import { Alert, Badge, LoadingState, Modal } from '../../components/ui'
import { loadWatchlistDetails } from '../../lib/watchlistApi'
import { WatchlistPoster } from './WatchlistPoster'

const TMDB_ID_PATTERN = /^(movie|tv):[1-9]\d*$/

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

function initialsFor(name) {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0].toUpperCase())
    .join('')
}

export function WatchlistDetailModal({
  item,
  savedItem,
  onAdd,
  onToggleWatched,
  onEdit,
  onRemove,
  onClose,
}) {
  const [details, setDetails] = useState(null)
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState('')
  const [busyAction, setBusyAction] = useState('')
  const [actionError, setActionError] = useState('')

  const tmdbId = typeof item?.id === 'string' && TMDB_ID_PATTERN.test(item.id) ? item.id : null
  const itemTitle = item?.title ?? ''
  const itemKind = item?.kind ?? 'movie'

  useEffect(() => {
    if (!item) return undefined
    let active = true
    setDetails(null)
    setLoading(true)
    setLoadError('')
    setActionError('')

    loadWatchlistDetails(tmdbId ? { tmdbId } : { title: itemTitle, kind: itemKind })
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
  }, [item, tmdbId, itemTitle, itemKind])

  if (!item) return null

  const title = details?.title ?? item.title
  const kind = details?.kind ?? item.kind
  const isMovie = kind === 'movie'
  const posterUrl = details?.poster_url ?? item.poster_url
  const rating = details?.rating ?? item.rating ?? null
  const overview = details?.overview ?? item.overview ?? null
  const year = details?.year ?? item.year ?? null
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
    if (busyAction) return
    setBusyAction('add')
    setActionError('')
    try {
      await onAdd({
        title,
        kind,
        poster_url: posterUrl ?? null,
        watched: false,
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
    try {
      await onToggleWatched(savedItem)
    } catch (failure) {
      setActionError(failure.message)
    } finally {
      setBusyAction('')
    }
  }

  return (
    <Modal
      isOpen
      title={title}
      subtitle={isMovie ? 'Movie' : 'Series'}
      onClose={busyAction ? null : onClose}
      className="watchlist-detail-modal"
    >
      <div className="watchlist-detail">
        {details?.backdrop_url && (
          <div className="watchlist-detail-backdrop">
            <img src={details.backdrop_url} alt="" loading="lazy" />
          </div>
        )}

        <div className="watchlist-detail-hero">
          <div className="watchlist-detail-poster">
            <WatchlistPoster key={posterUrl} url={posterUrl} kind={kind} />
          </div>

          <div className="watchlist-detail-summary">
            {details?.tagline && <p className="watchlist-detail-tagline">{details.tagline}</p>}

            <div className="watchlist-detail-meta">
              <span className="watchlist-detail-meta-item">
                {isMovie ? <Film size={14} aria-hidden="true" /> : <Tv size={14} aria-hidden="true" />}
                {isMovie ? 'Movie' : 'Series'}
              </span>
              {(formattedDate || year) && <span>{formattedDate || year}</span>}
              {runtimeLabel && (
                <span className="watchlist-detail-meta-item">
                  <Clock size={14} aria-hidden="true" />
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
                <Star size={15} aria-hidden="true" />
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

            {item.reason && <p className="watchlist-rec-reason">{item.reason}</p>}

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
                    onClick={() => onEdit(savedItem)}
                  >
                    <Pencil size={14} aria-hidden="true" /> Edit
                  </button>
                  <button
                    type="button"
                    className="danger-button"
                    disabled={Boolean(busyAction)}
                    onClick={() => onRemove(savedItem)}
                  >
                    <Trash2 size={14} aria-hidden="true" /> Remove
                  </button>
                </>
              ) : (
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

        {actionError && <Alert variant="error">{actionError}</Alert>}
        {loading && <LoadingState label="Loading full details" bar />}
        {!loading && loadError && <Alert variant="info">{loadError}</Alert>}

        {overview && (
          <section className="watchlist-detail-section">
            <h3>Overview</h3>
            <p className="watchlist-detail-overview">{overview}</p>
          </section>
        )}

        {(details?.directors?.length > 0 || details?.networks?.length > 0) && (
          <dl className="watchlist-detail-facts">
            {details.directors.length > 0 && (
              <div>
                <dt>{isMovie ? (details.directors.length > 1 ? 'Directors' : 'Director') : (details.directors.length > 1 ? 'Creators' : 'Creator')}</dt>
                <dd>{details.directors.join(', ')}</dd>
              </div>
            )}
            {details.networks.length > 0 && (
              <div>
                <dt>{details.networks.length > 1 ? 'Networks' : 'Network'}</dt>
                <dd>{details.networks.join(', ')}</dd>
              </div>
            )}
          </dl>
        )}

        {details?.cast?.length > 0 && (
          <section className="watchlist-detail-section">
            <h3>Top cast</h3>
            <ul className="watchlist-detail-cast">
              {details.cast.map((member) => (
                <li key={`${member.name}-${member.character ?? ''}`} className="watchlist-detail-cast-card">
                  <div className="watchlist-detail-cast-avatar" aria-hidden="true">
                    {member.profile_url ? (
                      <img src={member.profile_url} alt="" loading="lazy" />
                    ) : (
                      <span>{initialsFor(member.name)}</span>
                    )}
                  </div>
                  <div className="watchlist-detail-cast-copy">
                    <strong>{member.name}</strong>
                    {member.character && <span>{member.character}</span>}
                  </div>
                </li>
              ))}
            </ul>
          </section>
        )}

        {details && (
          <footer className="watchlist-catalog-credits" aria-label="Credits">
            <a href="https://www.themoviedb.org/" target="_blank" rel="noreferrer">
              <img src="/tmdb-logo.svg" alt="TMDB" width="56" />
            </a>
            <small>Powered by TMDB. This product uses the TMDB API but is not endorsed or certified by TMDB.</small>
          </footer>
        )}
      </div>
    </Modal>
  )
}
