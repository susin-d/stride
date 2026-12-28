import '../styles/pages/watchlist.css'
import { useState } from 'react'
import { Film, Plus, Search, Shuffle, Sparkles } from 'lucide-react'
import { Alert, ConfirmDialog, EmptyState, FilterBar, FilterPills, LoadingState, PageTemplate, SearchBar, SectionHeading, TabNav } from '../components/ui'
import { WatchlistCard } from './watchlist/WatchlistCard'
import { WatchlistForm } from './watchlist/WatchlistForm'
import { WatchlistRecommendations } from './watchlist/WatchlistRecommendations'
import { WatchlistSearchModal } from './watchlist/WatchlistSearchModal'
import { useWatchlist } from './watchlist/useWatchlist'
import { useWatchlistCatalogSearch } from './watchlist/useWatchlistCatalogSearch'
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

  const catalogSearch = useWatchlistCatalogSearch(query, kind)
  const isEmptyList = !loading && !error && items.length === 0
  const recommendations = useWatchlistRecommendations({
    enabled: activeTab === 'for-you' || (activeTab === 'list' && isEmptyList && !catalogSearch.active),
    kind,
    forceShuffle: activeTab === 'list' && isEmptyList,
  })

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
          search={(
            <SearchBar
              value={query}
              onChange={setQuery}
              placeholder="Search movies, series, anime…"
              ariaLabel="Search movies, series, and watchlist"
            />
          )}
          filters={<FilterPills ariaLabel="Filter by title type" items={TYPE_FILTERS} activeId={kind} onChange={setKind} />}
          actions={(
            <>
              <button
                type="button"
                className="secondary-button"
                disabled={recommendations.loading}
                onClick={() => {
                  setQuery('')
                  if (activeTab !== 'for-you') setActiveTab('for-you')
                  recommendations.shuffle()
                }}
              >
                <Shuffle size={15} aria-hidden="true" /> Random shows
              </button>
              <button type="button" className="primary-button" disabled={loading} onClick={() => setSearchOpen(true)}>
                <Plus size={16} aria-hidden="true" /> Add title
              </button>
            </>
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
      {catalogSearch.active ? (
        <div className="watchlist-sections">
          {activeTab === 'list' && visibleItems.length > 0 && (
            <section className="watchlist-section" aria-label="In your watchlist">
              <SectionHeading title="In your watchlist" />
              <ul className="watchlist-grid" aria-label="Matching watchlist titles">
                {visibleItems.map((item) => (
                  <WatchlistCard key={item.id} item={item} onEdit={setEditing} onRemove={setRemoving} />
                ))}
              </ul>
            </section>
          )}
          <section className="watchlist-section" aria-label="Catalog search results">
            <SectionHeading title={`Results for “${query.trim()}”`} />
            <WatchlistRecommendations
              items={catalogSearch.results}
              savedItems={items}
              loading={catalogSearch.loading}
              error={catalogSearch.error}
              onAdd={addRecommendation}
              loadingLabel={`Searching for “${query.trim()}”`}
              emptyTitle="No matching titles"
              emptyDescription="Try another title or click Add title to save it manually."
              ariaLabel="Catalog search results"
            />
          </section>
        </div>
      ) : activeTab === 'list' ? (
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
            items.length === 0 ? (
              <section className="watchlist-section" aria-label="Discover random shows">
                <SectionHeading
                  title="Discover random shows & movies"
                  action={(
                    <button
                      type="button"
                      className="secondary-button"
                      disabled={recommendations.loading}
                      onClick={recommendations.shuffle}
                    >
                      <Shuffle size={14} aria-hidden="true" /> Shuffle
                    </button>
                  )}
                />
                <WatchlistRecommendations
                  items={recommendations.items}
                  savedItems={items}
                  loading={recommendations.loading}
                  error={recommendations.error}
                  onRetry={recommendations.shuffle}
                  onAdd={addRecommendation}
                  loadingLabel="Finding random shows and movies"
                />
              </section>
            ) : (
              <EmptyState icon={Search} title="No matching titles in your list" description="Try another filter or type a title above to search TMDB." />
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
          loadingLabel={recommendations.isShuffled ? 'Shuffling random shows and movies' : 'Finding recommendations for you'}
        />
      )}
    </PageTemplate>
  )
}
