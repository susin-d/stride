import '../styles/pages/watchlist.css'
import { useState } from 'react'
import { Film, Plus, RefreshCw, Search, Sparkles } from 'lucide-react'
import { Alert, ConfirmDialog, EmptyState, FilterBar, FilterPills, LoadingState, PageTemplate, SearchBar, SectionHeading, TabNav } from '../components/ui'
import { WatchlistCard } from './watchlist/WatchlistCard'
import { WatchlistDetailModal } from './watchlist/WatchlistDetailModal'
import { WatchlistForm } from './watchlist/WatchlistForm'
import { WatchlistRecommendations } from './watchlist/WatchlistRecommendations'
import { WatchlistSearchModal } from './watchlist/WatchlistSearchModal'
import { useWatchlist } from './watchlist/useWatchlist'
import { useWatchlistCatalogSearch } from './watchlist/useWatchlistCatalogSearch'
import { useWatchlistRecommendations } from './watchlist/useWatchlistRecommendations'

function normalizeKey(title, kind) {
  return `${kind}:${title.trim().toLowerCase().replace(/\s+/g, ' ')}`
}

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
  const [selectedHistory, setSelectedHistory] = useState([])
  const [editing, setEditing] = useState(null)
  const [removing, setRemoving] = useState(null)

  const selected = selectedHistory[selectedHistory.length - 1] ?? null
  const previousSelected = selectedHistory.length > 1 ? selectedHistory[selectedHistory.length - 2] : null
  const openDetails = (entry) => setSelectedHistory([entry])
  const openRelatedDetails = (entry) => setSelectedHistory((stack) => [...stack, entry])
  const goBackDetails = () => setSelectedHistory((stack) => stack.slice(0, -1))
  const closeDetails = () => setSelectedHistory([])

  const catalogSearch = useWatchlistCatalogSearch(query, kind)
  const isEmptyList = !loading && !error && items.length === 0
  const recommendations = useWatchlistRecommendations({
    enabled: activeTab === 'for-you' || (activeTab === 'list' && isEmptyList && !catalogSearch.active),
    kind,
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
    const removedId = removing.id
    await remove(removedId)
    setRemoving(null)
    setSelectedHistory((stack) => (stack[stack.length - 1]?.id === removedId ? stack.slice(0, -1) : stack))
  }
  const addMatch = async (entry) => {
    await save(null, entry)
    clearFilters()
  }
  const addRecommendation = async (entry) => {
    await save(null, entry)
  }
  const toggleWatched = async (saved) => {
    await save(saved.id, {
      title: saved.title,
      kind: saved.kind,
      poster_url: saved.poster_url ?? null,
      watched: !saved.watched,
    })
  }
  const selectedSavedItem = selected
    ? items.find((entry) => entry.id === selected.id)
      ?? items.find((entry) => normalizeKey(entry.title, entry.kind) === normalizeKey(selected.title, selected.kind))
      ?? null
    : null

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
              {activeTab === 'for-you' && (
                <button
                  type="button"
                  className="secondary-button"
                  disabled={recommendations.loading}
                  onClick={recommendations.refresh}
                >
                  <RefreshCw size={15} aria-hidden="true" /> Refresh
                </button>
              )}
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
              onSelect={(entry) => {
                setSearchOpen(false)
                openDetails(entry)
              }}
              onClose={() => setSearchOpen(false)}
              onManualEntry={() => {
                setSearchOpen(false)
                setEditing({})
              }}
            />
          )}
          {selected && (
            <WatchlistDetailModal
              item={selected}
              savedItem={selectedSavedItem}
              previousTitle={previousSelected?.title ?? null}
              onBack={goBackDetails}
              onSelectRelated={openRelatedDetails}
              onAdd={addRecommendation}
              onToggleWatched={toggleWatched}
              onEdit={(saved) => {
                closeDetails()
                setEditing(saved)
              }}
              onRemove={setRemoving}
              onClose={closeDetails}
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
                  <WatchlistCard key={item.id} item={item} onSelect={openDetails} onEdit={setEditing} onRemove={setRemoving} />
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
              onSelect={openDetails}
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
                <WatchlistCard key={item.id} item={item} onSelect={openDetails} onEdit={setEditing} onRemove={setRemoving} />
              ))}
            </ul>
          )}
          {!loading && !error && visibleItems.length === 0 && (
            items.length === 0 ? (
              <section className="watchlist-section" aria-label="Discover movies and series">
                <SectionHeading title="Discover movies & series" />
                <WatchlistRecommendations
                  items={recommendations.items}
                  savedItems={items}
                  loading={recommendations.loading}
                  error={recommendations.error}
                  onRetry={recommendations.refresh}
                  onAdd={addRecommendation}
                  onSelect={openDetails}
                  loadingLabel="Finding shows and movies"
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
          onSelect={openDetails}
          loadingLabel="Finding recommendations for you"
        />
      )}
    </PageTemplate>
  )
}
