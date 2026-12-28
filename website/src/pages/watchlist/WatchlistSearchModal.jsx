import { useRef, useState } from 'react'
import { Plus } from 'lucide-react'
import { Alert, LoadingState, Modal, ModalActions, SearchBar } from '../../components/ui'
import { searchWatchlistCatalog } from '../../lib/watchlistApi'
import { WatchlistPoster } from './WatchlistPoster'

export function WatchlistSearchModal({ onAdd, onSelect, onManualEntry, onClose }) {
  const [query, setQuery] = useState('')
  const [results, setResults] = useState(null)
  const [searching, setSearching] = useState(false)
  const [adding, setAdding] = useState(null)
  const [error, setError] = useState('')
  const busy = useRef(false)

  const changeQuery = (value) => {
    setQuery(value)
    setResults(null)
    setError('')
  }

  const search = async (event) => {
    event.preventDefault()
    const title = query.trim()
    if (!title || busy.current) return
    busy.current = true
    setSearching(true)
    setResults(null)
    setError('')
    try {
      setResults(await searchWatchlistCatalog(title))
    } catch (failure) {
      setError(failure.message)
    } finally {
      busy.current = false
      setSearching(false)
    }
  }

  const add = async ({ id, title, kind, poster_url }) => {
    if (busy.current) return
    busy.current = true
    setAdding(id)
    setError('')
    try {
      await onAdd({ title, kind, poster_url, watched: false })
      onClose()
    } catch (failure) {
      setError(failure.message)
    } finally {
      busy.current = false
      setAdding(null)
    }
  }

  return (
    <Modal isOpen title="Find a movie or series" onClose={adding ? null : onClose}>
      <form className="watchlist-catalog-search" onSubmit={search} aria-busy={searching}>
        <SearchBar
          value={query}
          onChange={changeQuery}
          placeholder="Movie or series name"
          ariaLabel="Movie or series name"
          disabled={searching || Boolean(adding)}
          maxLength={200}
          data-modal-initial-focus
        />
        <button className="primary-button" type="submit" disabled={!query.trim() || searching || Boolean(adding)}>Search</button>
      </form>
      {error && <Alert variant="error">{error}</Alert>}
      {searching && <LoadingState label="Searching movies and series" />}
      {results?.length === 0 && <p role="status">No matching movies or series. Try another title.</p>}
      {results?.length > 0 && (
        <ul className="watchlist-catalog-results" aria-label="Title search results" aria-busy={Boolean(adding)}>
          {results.map((item) => (
            <li key={item.id}>
              <button
                type="button"
                className="watchlist-catalog-result-trigger"
                aria-label={`View details for ${item.title}`}
                disabled={Boolean(adding)}
                onClick={() => onSelect?.(item)}
              >
                <WatchlistPoster url={item.poster_url} kind={item.kind} />
                <span className="watchlist-catalog-result-copy">
                  <strong>{item.title}</strong>
                  <small>{item.kind === 'movie' ? 'Movie' : 'Series'}{item.year && ` · ${item.year}`}</small>
                </span>
              </button>
              <button
                type="button"
                className="secondary-button"
                aria-label={`Add ${item.title}${item.year ? ` (${item.year})` : ''}`}
                disabled={Boolean(adding)}
                onClick={() => add(item)}
              >
                <Plus size={14} aria-hidden="true" /> {adding === item.id ? 'Adding…' : 'Add'}
              </button>
            </li>
          ))}
        </ul>
      )}
      <footer className="watchlist-catalog-credits" aria-label="Credits">
        <a href="https://www.themoviedb.org/" target="_blank" rel="noreferrer">
          <img src="/tmdb-logo.svg" alt="TMDB" width="56" />
        </a>
        <small>This product uses the TMDB API but is not endorsed or certified by TMDB.</small>
      </footer>
      <ModalActions>
        <button className="secondary-button" type="button" onClick={onManualEntry} disabled={Boolean(adding)}>Add manually</button>
      </ModalActions>
    </Modal>
  )
}
