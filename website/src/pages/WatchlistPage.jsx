import '../styles/pages/watchlist.css'
import { useState } from 'react'
import { Film, Plus, Search } from 'lucide-react'
import { Alert, ConfirmDialog, EmptyState, FilterBar, FilterPills, LoadingState, PageTemplate, SearchBar } from '../components/ui'
import { WatchlistCard } from './watchlist/WatchlistCard'
import { WatchlistForm } from './watchlist/WatchlistForm'
import { WatchlistSearchModal } from './watchlist/WatchlistSearchModal'
import { useWatchlist } from './watchlist/useWatchlist'

const TYPE_FILTERS = [
  { id: 'all', label: 'All' },
  { id: 'movie', label: 'Movies' },
  { id: 'series', label: 'Series' },
]

export function WatchlistPage() {
  const { items, loading, error, retry, save, remove } = useWatchlist()
  const [query, setQuery] = useState('')
  const [kind, setKind] = useState('all')
  const [searchOpen, setSearchOpen] = useState(false)
  const [editing, setEditing] = useState(null)
  const [removing, setRemoving] = useState(null)
  const searchText = query.trim().toLowerCase()
  const isFiltered = Boolean(searchText || kind !== 'all')
  const visibleItems = items.filter((item) =>
    (kind === 'all' || item.kind === kind) && item.title.toLowerCase().includes(searchText),
  )
  const clearFilters = () => {
    setQuery('')
    setKind('all')
  }
  const confirmRemoval = async () => {
    await remove(removing.id)
    setRemoving(null)
  }
  const addMatch = async (entry) => {
    await save(null, entry)
    clearFilters()
  }

  return (
    <PageTemplate
      title="Watchlist"
      notices={error && (
        <Alert variant="error">
          {error} <button type="button" className="secondary-button" onClick={retry}>Try again</button>
        </Alert>
      )}
      toolbar={(
        <FilterBar
          search={<SearchBar value={query} onChange={setQuery} placeholder="Search titles…" ariaLabel="Search watchlist" />}
          filters={<FilterPills ariaLabel="Filter by title type" items={TYPE_FILTERS} activeId={kind} onChange={setKind} />}
          actions={(
            <button type="button" className="primary-button" disabled={loading} onClick={() => setSearchOpen(true)}>
              <Plus size={16} aria-hidden="true" /> Add title
            </button>
          )}
          isFiltered={isFiltered}
          onReset={clearFilters}
        />
      )}
      overlays={(
        <>
          {searchOpen && (
            <WatchlistSearchModal
              onAdd={addMatch}
              onClose={() => setSearchOpen(false)}
              onManualEntry={() => {
                setSearchOpen(false)
                setEditing({})
              }}
            />
          )}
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
      {loading && <LoadingState label="Loading watchlist" bar />}
      {!loading && visibleItems.length > 0 && (
        <ul className="watchlist-grid" aria-label="Watchlist titles">
          {visibleItems.map((item) => (
            <WatchlistCard key={item.id} item={item} onEdit={setEditing} onRemove={setRemoving} />
          ))}
        </ul>
      )}
      {!loading && !error && visibleItems.length === 0 && (
        isFiltered ? (
          <EmptyState icon={Search} title="No matching titles" description="Try another search or clear the filters." />
        ) : (
          <EmptyState icon={Film} title="Your watchlist is empty" description="Search for a movie or series to save it with its poster." />
        )
      )}
    </PageTemplate>
  )
}
