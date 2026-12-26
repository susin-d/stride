import { Trash2 } from 'lucide-react'
import { Badge } from '../../components/ui'
import { WatchlistPoster } from './WatchlistPoster'

export function WatchlistCard({ item, onEdit, onRemove }) {
  const isMovie = item.kind === 'movie'

  return (
    <li className="watchlist-card">
      <button type="button" className="watchlist-card-edit" aria-label={`Edit ${item.title}`} onClick={() => onEdit(item)}>
        <WatchlistPoster key={item.poster_url} url={item.poster_url} kind={item.kind} />
        <span className="watchlist-card-title">{item.title}</span>
      </button>
      <div className="watchlist-card-meta">
        <span>{isMovie ? 'Movie' : 'Series'}</span>
        <Badge variant={item.watched ? 'success' : 'default'}>{item.watched ? 'Watched' : 'To watch'}</Badge>
        <button type="button" className="icon-button" aria-label={`Remove ${item.title}`} onClick={() => onRemove(item)}>
          <Trash2 size={15} aria-hidden="true" />
        </button>
      </div>
    </li>
  )
}
