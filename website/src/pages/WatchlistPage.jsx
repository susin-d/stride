import '../styles/pages/watchlist.css'
import { useState } from 'react'
import { Film, Plus, RefreshCw, Search, SlidersHorizontal, Sparkles } from 'lucide-react'
import { Alert, ConfirmDialog, EmptyState, FilterBar, FilterPills, LoadingState, PageTemplate, SearchBar, SectionHeading, TabNav } from '../components/ui'
import { WatchlistCard } from './watchlist/WatchlistCard'
import { WatchlistFilterPanel } from './watchlist/WatchlistFilterPanel'
import { YEAR_PRESETS } from './watchlist/watchlistFilters'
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

export function WatchlistPage({ onOpenTitle }) {
  const { items, loading, error, retry, save, remove } = useWatchlist()
  const [activeTab, setActiveTab] = useState('list')
  const [query, setQuery] = useState('')
  const [kind, setKind] = useState('all')
  const [genre, setGenre] = useState('')
  const [yearPreset, setYearPreset] = useState('')
  const [minRating, setMinRating] = useState('')
  const [sort, setSort] = useState('relevance')
  const [watchStatus, setWatchStatus] = useState('all')
  const [filtersOpen, setFiltersOpen] = useState(false)
  const [searchOpen, setSearchOpen] = useState(false)
  const [editing, setEditing] = useState(null)
  const [removing, setRemoving] = useState(null)

  const selectedYear = YEAR_PRESETS.find((preset) => preset.id === yearPreset) ?? YEAR_PRESETS[0]
  const parsedMinRating = minRating ? Number(minRating) : null
  const activeFilterCount = [
    genre,
    yearPreset,
    minRating,
    sort !== 'relevance' ? sort : '',
    activeTab === 'list' && watchStatus !== 'all' ? watchStatus : '',
  ].filter(Boolean).length

  const catalogSearch = useWatchlistCatalogSearch(query, {
    kind,
    genre,
    yearFrom: selectedYear.from,
    yearTo: selectedYear.to,
    minRating: parsedMinRating,
    sort,
  })
  const isEmptyList = !loading && !error && items.length === 0
  const recommendations = useWatchlistRecommendations({
    enabled: activeTab === 'for-you' || (activeTab === 'list' && isEmptyList && !catalogSearch.active),
    kind,
  })

  const searchText = query.trim().toLowerCase()
  const isFiltered = Boolean(searchText || kind !== 'all' || activeFilterCount > 0)
  const visibleItems = items.filter((item) => {
    if (kind !== 'all' && item.kind !== kind) return false
    if (watchStatus === 'watched' && !item.watched) return false
    if (watchStatus === 'to-watch' && item.watched) return false
    return item.title.toLowerCase().includes(searchText)
  })

  const clearFilters = () => {
    setQuery('')
    setKind('all')
    setGenre('')
    setYearPreset('')
    setMinRating('')
    setSort('relevance')
    setWatchStatus('all')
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
  const openDetails = (entry) => {
    if (entry?.id) onOpenTitle?.(entry.id)
  }

  const catalogHeading = query.trim().length >= 2
    ? `Results for “${query.trim()}”`
    : 'Filtered catalog results'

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
        <div className="watchlist-toolbar">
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
                  className={filtersOpen || activeFilterCount > 0 ? 'primary-button' : 'secondary-button'}
                  aria-expanded={filtersOpen}
                  onClick={() => setFiltersOpen((open) => !open)}
                >
                  <SlidersHorizontal size={15} aria-hidden="true" />
                  Filters{activeFilterCount > 0 ? ` (${activeFilterCount})` : ''}
                </button>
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
          {filtersOpen && (
            <WatchlistFilterPanel
              genre={genre}
              onGenreChange={setGenre}
              yearPreset={yearPreset}
              onYearPresetChange={setYearPreset}
              minRating={minRating}
              onMinRatingChange={setMinRating}
              sort={sort}
              onSortChange={setSort}
              watchStatus={watchStatus}
              onWatchStatusChange={setWatchStatus}
              showStatusFilter={activeTab === 'list'}
            />
          )}
        </div>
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
          {activeTab === 'list' && visibleItems.length > 0 && !catalogSearch.hasCatalogFilters && (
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
            <SectionHeading title={catalogHeading} />
            <WatchlistRecommendations
              items={catalogSearch.results}
              savedItems={items}
              loading={catalogSearch.loading}
              loadingMore={catalogSearch.loadingMore}
              error={catalogSearch.error}
              loadMoreError={catalogSearch.loadMoreError}
              hasMore={catalogSearch.hasMore}
              onLoadMore={catalogSearch.loadMore}
              onAdd={addRecommendation}
              onSelect={openDetails}
              loadingLabel={query.trim().length >= 2 ? `Searching for “${query.trim()}”` : 'Finding matching titles'}
              emptyTitle="No matching titles"
              emptyDescription="Try adjusting your filters or search query."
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
                  loadingMore={recommendations.loadingMore}
                  error={recommendations.error}
                  loadMoreError={recommendations.loadMoreError}
                  hasMore={recommendations.hasMore}
                  onLoadMore={recommendations.loadMore}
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
          loadingMore={recommendations.loadingMore}
          error={recommendations.error}
          loadMoreError={recommendations.loadMoreError}
          hasMore={recommendations.hasMore}
          onLoadMore={recommendations.loadMore}
          onRetry={recommendations.refresh}
          onAdd={addRecommendation}
          onSelect={openDetails}
          loadingLabel="Finding recommendations for you"
        />
      )}
    </PageTemplate>
  )
}
