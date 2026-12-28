import '../styles/pages/watchlist.css'
import { useState } from 'react'
import { Film, Plus, RefreshCw, Search, Sparkles } from 'lucide-react'
import { Alert, ConfirmDialog, EmptyState, FilterBar, FilterPills, LoadingState, PageTemplate, SearchBar, TabNav } from '../components/ui'
import { WatchlistCard } from './watchlist/WatchlistCard'
import { WatchlistForm } from './watchlist/WatchlistForm'
import { WatchlistRecommendations } from './watchlist/WatchlistRecommendations'
import { WatchlistSearchModal } from './watchlist/WatchlistSearchModal'
import { useWatchlist } from './watchlist/useWatchlist'
import { useWatchlistRecommendations } from './watchlist/useWatchlistRecommendations'

const TABS = [
  { id: 'list', label: 'My list', icon: Film },
  { id: 'for-you', label: 'For you', icon: Sparkles },
]

const TYPE_FILTERS = [
  { id: 'all', label: 'All' },
  { id: 'movie', label: 'Movies' },
  { id: 'series', label: 'Series' },
]

export function WatchlistPage() {
  const { items, loading, error, retry, save, remove } = useWatchlist()
  const [activeTab, setActiveTab] = useState('list')
  const [query, setQuery] = useState('')
  const [kind, setKind] = useState('all')
  const [searchOpen, setSearchOpen] = useState(false)
  const [editing, setEditing] = useState(null)
  const [removing, setRemoving] = useState(null)

  const recommendations = useWatchlistRecommendations({
    enabled: activeTab === 'for-you',
    kind,
  })

  const searchText = query.trim().toLowerCase()
  const isFiltered = activeTab === 'list' ? Boolean(searchText || kind !== 'all') : kind !== 'all'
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
  const addRecommendation = async (entry) => {
    await save(null, entry)
  }

  return (
    <PageTemplate
      title="Watchlist"
      tabs={(
        <TabNav
          tabs={TABS}
          activeTab={activeTab}
          onChange={setActiveTab}
          ariaLabel="Watchlist sections"
        />
      )}
      notices={activeTab === 'list' && error && (
        <Alert variant="error">
          {error} <button type="button" className="secondary-button" onClick={retry}>Try again</button>
        </Alert>
      )}
      toolbar={(
        <FilterBar
          search={activeTab === 'list' ? (
            <SearchBar value={query} onChange={setQuery} placeholder="Search titles…" ariaLabel="Search watchlist" />
          ) : null}
          filters={<FilterPills ariaLabel="Filter by title type" items={TYPE_FILTERS} activeId={kind} onChange={setKind} />}
          actions={activeTab === 'list' ? (
            <button type="button" className="primary-button" disabled={loading} onClick={() => setSearchOpen(true)}>
              <Plus size={16} aria-hidden="true" /> Add title
            </button>
          ) : (
            <button type="button" className="secondary-button" disabled={recommendations.loading} onClick={recommendations.refresh}>
              <RefreshCw size={15} aria-hidden="true" /> Refresh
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
      {activeTab === 'list' ? (
        <>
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
        </>
      ) : (
        <WatchlistRecommendations
          items={recommendations.items}
          savedItems={items}
          loading={recommendations.loading}
          error={recommendations.error}
          onRetry={recommendations.refresh}
          onAdd={addRecommendation}
        />
      )}
    </PageTemplate>
  )
}
