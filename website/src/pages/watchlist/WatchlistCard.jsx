import { Pencil, Trash2 } from 'lucide-react'
import { Badge } from '../../components/ui'
import { WatchlistPoster } from './WatchlistPoster'

export function WatchlistCard({ item, onSelect, onEdit, onRemove }) {
  const isMovie = item.kind === 'movie'
  const episodesWatched = item.episodes_watched ?? 0
  const totalEpisodes = item.total_episodes ?? null
  const showProgress = !isMovie && (episodesWatched > 0 || totalEpisodes > 0)
  const percent = totalEpisodes && totalEpisodes > 0
    ? Math.min(100, Math.round((episodesWatched / totalEpisodes) * 100))
    : 0

  return (
    <li className="watchlist-card">
      <button
        type="button"
        className="watchlist-card-edit"
        aria-label={`View details for ${item.title}`}
        onClick={() => onSelect(item)}
      >
        <WatchlistPoster key={item.poster_url} url={item.poster_url} kind={item.kind} />
        <span className="watchlist-card-title">{item.title}</span>
      </button>
      {showProgress && (
        <div className="watchlist-card-progress">
          <span>
            {totalEpisodes ? `${episodesWatched}/${totalEpisodes} ep` : `${episodesWatched} ep`}
          </span>
          {totalEpisodes > 0 && (
            <div className="watchlist-milestone-track" aria-hidden="true">
              <div className="watchlist-milestone-fill" style={{ '--progress': `${percent}%` }} />
            </div>
          )}
        </div>
      )}
      <div className="watchlist-card-meta">
        <span>{isMovie ? 'Movie' : 'Series'}</span>
        <Badge variant={item.watched ? 'success' : 'default'}>{item.watched ? 'Watched' : 'To watch'}</Badge>
        <div className="watchlist-card-actions">
          <button type="button" className="icon-button" aria-label={`Edit ${item.title}`} onClick={() => onEdit(item)}>
            <Pencil size={15} aria-hidden="true" />
          </button>
          <button type="button" className="icon-button" aria-label={`Remove ${item.title}`} onClick={() => onRemove(item)}>
            <Trash2 size={15} aria-hidden="true" />
          </button>
        </div>
      </div>
    </li>
  )
}
