import '../styles/pages/watchlist.css'
import '../styles/pages/watchlist-detail.css'
import { useEffect, useState } from 'react'
import { Film, Tv } from 'lucide-react'
import { Alert, FilterPills, LoadingState, PageTemplate, SectionHeading } from '../components/ui'
import { loadWatchlistEntity } from '../lib/watchlistApi'
import { WatchlistRecommendations } from './watchlist/WatchlistRecommendations'
import { useWatchlist } from './watchlist/useWatchlist'

const TYPE_FILTERS = [
  { id: 'all', label: 'All' },
  { id: 'movie', label: 'Movies' },
  { id: 'series', label: 'Series' },
]

export function WatchlistEntityPage({ entityKey, onBack, onOpenTitle }) {
  const { items: savedItems, save } = useWatchlist()
  const [catalog, setCatalog] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [kind, setKind] = useState('all')

  const [entityType, entityId] = typeof entityKey === 'string' ? entityKey.split(':') : ['', '']

  useEffect(() => {
    if (!entityType || !entityId) {
      setLoading(false)
      return undefined
    }
    let active = true
    setCatalog(null)
    setLoading(true)
    setError('')

    loadWatchlistEntity(entityType, entityId)
      .then((data) => {
        if (active) setCatalog(data)
      })
      .catch((failure) => {
        if (active) setError(failure.message)
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    return () => {
      active = false
    }
  }, [entityType, entityId])

  const allItems = catalog?.items ?? []
  const filteredItems = kind === 'all' ? allItems : allItems.filter((item) => item.kind === kind)
  const hasBothKinds = entityType === 'person'
    && allItems.some((item) => item.kind === 'movie')
    && allItems.some((item) => item.kind === 'series')

  return (
    <PageTemplate
      onBack={onBack}
      backLabel="Back"
      title={catalog?.name ?? (entityType === 'network' ? 'Network' : 'Creator')}
      description={catalog?.subtitle || undefined}
      notices={error && <Alert variant="error">{error}</Alert>}
    >
      <div className="watchlist-entity-page">
        {loading && <LoadingState label="Loading titles" bar />}

        {catalog && (
          <>
            {(catalog.image_url || catalog.description) && (
              <section className="watchlist-entity-header">
                {catalog.image_url && (
                  <div className={`watchlist-entity-media ${entityType === 'network' ? 'is-logo' : ''}`}>
                    <img src={catalog.image_url} alt={catalog.name} />
                  </div>
                )}
                <div className="watchlist-entity-copy">
                  <div className="watchlist-detail-meta">
                    <span className="watchlist-detail-meta-item">
                      {entityType === 'network' ? <Tv size={15} aria-hidden="true" /> : <Film size={15} aria-hidden="true" />}
                      {entityType === 'network' ? 'Network' : 'Creator / Cast'}
                    </span>
                    {catalog.subtitle && <span>{catalog.subtitle}</span>}
                    <span>{allItems.length} {allItems.length === 1 ? 'title' : 'titles'}</span>
                  </div>
                  {catalog.description && (
                    <p className="watchlist-entity-bio">{catalog.description}</p>
                  )}
                </div>
              </section>
            )}

            <section className="watchlist-section" aria-label={`Titles from ${catalog.name}`}>
              <div className="watchlist-entity-bar">
                <SectionHeading title={`All shows & movies (${filteredItems.length})`} />
                {hasBothKinds && (
                  <FilterPills ariaLabel="Filter by title type" items={TYPE_FILTERS} activeId={kind} onChange={setKind} />
                )}
              </div>
              <WatchlistRecommendations
                items={filteredItems}
                savedItems={savedItems}
                loading={false}
                error=""
                onAdd={(entry) => save(null, entry)}
                onSelect={(entry) => onOpenTitle(entry.id)}
                emptyTitle="No titles found"
                emptyDescription="No movies or series were returned for this selection."
                ariaLabel={`Titles for ${catalog.name}`}
              />
            </section>
          </>
        )}
      </div>
    </PageTemplate>
  )
}
