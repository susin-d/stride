import { useState } from 'react'
import { CalendarClock, ChevronDown, ChevronUp, ExternalLink, Star } from 'lucide-react'
import { Badge } from '../../components/ui'
import { WatchlistPoster } from './WatchlistPoster'

const INITIAL_SEASONS_SHOWN = 4

function initialsFor(name) {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0].toUpperCase())
    .join('')
}

function formatMoney(amount) {
  if (!amount || amount <= 0) return null
  if (amount >= 1_000_000_000) return `$${(amount / 1_000_000_000).toFixed(2).replace(/\.00$/, '')}B`
  if (amount >= 1_000_000) return `$${Math.round(amount / 1_000_000)}M`
  return `$${amount.toLocaleString()}`
}

function formatDate(dateStr) {
  if (!dateStr) return null
  const parsed = new Date(`${dateStr}T00:00:00`)
  if (Number.isNaN(parsed.getTime())) return dateStr
  return parsed.toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' })
}

function isFutureDate(dateStr) {
  if (!dateStr) return false
  const parsed = new Date(`${dateStr}T00:00:00`)
  if (Number.isNaN(parsed.getTime())) return false
  const today = new Date()
  today.setHours(0, 0, 0, 0)
  return parsed > today
}

function ProviderGroup({ label, providers }) {
  if (!providers?.length) return null
  return (
    <div className="watchlist-provider-group">
      <span className="watchlist-provider-label">{label}</span>
      <ul className="watchlist-provider-list">
        {providers.map((provider) => (
          <li key={provider.name} className="watchlist-provider-chip">
            {provider.logo_url && <img src={provider.logo_url} alt="" loading="lazy" />}
            <span>{provider.name}</span>
          </li>
        ))}
      </ul>
    </div>
  )
}

export function WatchlistDetailSections({ details, isMovie, onSelectRelated, onOpenEntity }) {
  const [showAllSeasons, setShowAllSeasons] = useState(false)
  if (!details) return null

  const budgetLabel = isMovie ? formatMoney(details.budget) : null
  const revenueLabel = isMovie ? formatMoney(details.revenue) : null
  const directorLinks = details.director_links ?? []
  const networkLinks = details.network_links ?? []
  const hasDirectors = directorLinks.length > 0 || details.directors?.length > 0
  const hasNetworks = networkLinks.length > 0 || details.networks?.length > 0
  const hasFacts = Boolean(hasDirectors || hasNetworks || budgetLabel || revenueLabel)

  const seasons = details.seasons ?? []
  const visibleSeasons = showAllSeasons ? seasons : seasons.slice(0, INITIAL_SEASONS_SHOWN)
  const hiddenSeasonsCount = Math.max(0, seasons.length - INITIAL_SEASONS_SHOWN)
  const nextEpisode = details.next_episode_to_air

  return (
    <>
      {hasFacts && (
        <dl className="watchlist-detail-facts">
          {hasDirectors && (
            <div>
              <dt>{isMovie ? ((directorLinks.length || details.directors.length) > 1 ? 'Directors' : 'Director') : ((directorLinks.length || details.directors.length) > 1 ? 'Creators' : 'Creator')}</dt>
              <dd className="watchlist-entity-links">
                {directorLinks.length > 0 ? directorLinks.map((person) => (
                  <button
                    key={person.id}
                    type="button"
                    className="watchlist-entity-link"
                    onClick={() => onOpenEntity?.('person', person.id)}
                  >
                    {person.name}
                  </button>
                )) : details.directors.join(', ')}
              </dd>
            </div>
          )}
          {hasNetworks && (
            <div>
              <dt>{(networkLinks.length || details.networks.length) > 1 ? 'Networks' : 'Network'}</dt>
              <dd className="watchlist-entity-links">
                {networkLinks.length > 0 ? networkLinks.map((net) => (
                  <button
                    key={net.id}
                    type="button"
                    className="watchlist-entity-link"
                    onClick={() => onOpenEntity?.('network', net.id)}
                  >
                    {net.name}
                  </button>
                )) : details.networks.join(', ')}
              </dd>
            </div>
          )}
          {budgetLabel && (
            <div>
              <dt>Budget</dt>
              <dd>{budgetLabel}</dd>
            </div>
          )}
          {revenueLabel && (
            <div>
              <dt>Box office</dt>
              <dd>{revenueLabel}</dd>
            </div>
          )}
        </dl>
      )}

      {details.watch_providers && (
        <section className="watchlist-detail-section">
          <div className="watchlist-detail-section-header">
            <h3>Where to watch ({details.watch_providers.region})</h3>
            {details.watch_providers.link && (
              <a
                className="watchlist-detail-inline-link"
                href={details.watch_providers.link}
                target="_blank"
                rel="noreferrer"
              >
                All options <ExternalLink size={12} aria-hidden="true" />
              </a>
            )}
          </div>
          <div className="watchlist-detail-providers">
            <ProviderGroup label="Stream" providers={details.watch_providers.stream} />
            <ProviderGroup label="Rent" providers={details.watch_providers.rent} />
            <ProviderGroup label="Buy" providers={details.watch_providers.buy} />
          </div>
        </section>
      )}

      {!isMovie && seasons.length > 0 && (
        <section className="watchlist-detail-section">
          <div className="watchlist-detail-section-header">
            <h3>Seasons ({seasons.length})</h3>
            {nextEpisode?.air_date && (
              <span className="watchlist-next-episode">
                <CalendarClock size={13} aria-hidden="true" />
                Next: {nextEpisode.season_number != null && `S${nextEpisode.season_number}`}
                {nextEpisode.episode_number != null && ` E${nextEpisode.episode_number}`}
                {nextEpisode.name ? ` “${nextEpisode.name}”` : ''} · {formatDate(nextEpisode.air_date)}
              </span>
            )}
          </div>
          <ul className="watchlist-detail-seasons">
            {visibleSeasons.map((season) => {
              const matchingNext = nextEpisode?.season_number === season.season_number ? nextEpisode : null
              const airDateFormatted = formatDate(season.air_date || matchingNext?.air_date)
              const upcoming = isFutureDate(season.air_date || matchingNext?.air_date)
              const isAnnouncedTba = !upcoming && (season.episode_count === 0 || (!season.air_date && !season.overview))
              return (
                <li key={season.season_number} className="watchlist-season-card">
                  <div className="watchlist-season-poster">
                    <WatchlistPoster url={season.poster_url} kind="series" />
                  </div>
                  <div className="watchlist-season-body">
                    <div className="watchlist-season-heading">
                      <strong>{season.name}</strong>
                      <div className="watchlist-season-meta">
                        {upcoming && <Badge variant="info">Upcoming</Badge>}
                        {isAnnouncedTba && <Badge variant="default">Announced · TBA</Badge>}
                        {airDateFormatted && (
                          <span>{upcoming ? `Premieres ${airDateFormatted}` : airDateFormatted}</span>
                        )}
                        {season.episode_count != null && season.episode_count > 0 && (
                          <span>{season.episode_count} {season.episode_count === 1 ? 'episode' : 'episodes'}</span>
                        )}
                        {season.rating != null && (
                          <span className="watchlist-season-rating">
                            <Star size={11} aria-hidden="true" /> {season.rating.toFixed(1)}
                          </span>
                        )}
                      </div>
                    </div>
                    {season.overview ? (
                      <p className="watchlist-season-overview">{season.overview}</p>
                    ) : upcoming ? (
                      <p className="watchlist-season-overview">
                        Scheduled to premiere {airDateFormatted}. Episode details will appear as they are published on TMDB.
                      </p>
                    ) : isAnnouncedTba ? (
                      <p className="watchlist-season-overview">
                        Announced — release date and episode list have not been published on TMDB yet.
                      </p>
                    ) : null}
                  </div>
                </li>
              )
            })}
          </ul>
          {hiddenSeasonsCount > 0 && (
            <button
              type="button"
              className="secondary-button watchlist-seasons-toggle"
              onClick={() => setShowAllSeasons((open) => !open)}
            >
              {showAllSeasons ? (
                <>
                  <ChevronUp size={14} aria-hidden="true" /> Show fewer seasons
                </>
              ) : (
                <>
                  <ChevronDown size={14} aria-hidden="true" /> Show {hiddenSeasonsCount} more {hiddenSeasonsCount === 1 ? 'season' : 'seasons'}
                </>
              )}
            </button>
          )}
        </section>
      )}

      {details.cast?.length > 0 && (
        <section className="watchlist-detail-section">
          <h3>Top cast</h3>
          <ul className="watchlist-detail-cast">
            {details.cast.map((member) => (
              <li key={`${member.id ?? member.name}-${member.character ?? ''}`}>
                <button
                  type="button"
                  className="watchlist-detail-cast-card"
                  disabled={!member.id}
                  onClick={() => member.id && onOpenEntity?.('person', member.id)}
                >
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
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}

      {details.recommendations?.length > 0 && (
        <section className="watchlist-detail-section">
          <h3>More like this</h3>
          <ul className="watchlist-detail-related">
            {details.recommendations.map((related) => (
              <li key={related.id}>
                <button
                  type="button"
                  className="watchlist-related-card"
                  aria-label={`View details for ${related.title}`}
                  onClick={() => onSelectRelated?.(related)}
                >
                  <WatchlistPoster url={related.poster_url} kind={related.kind} />
                  <span className="watchlist-related-title">{related.title}</span>
                  <span className="watchlist-related-meta">
                    {related.year && <span>{related.year}</span>}
                    {related.rating != null && (
                      <span className="watchlist-related-rating">
                        <Star size={11} aria-hidden="true" /> {related.rating.toFixed(1)}
                      </span>
                    )}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}
    </>
  )
}
