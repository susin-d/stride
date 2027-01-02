import { apiRequest } from './request'

function request(path = '', options = {}) {
  return apiRequest(path, {
    basePath: '/watchlist',
    errorMessage: 'The watchlist is unavailable right now.',
    useCache: false,
    ...options,
  })
}

export async function loadWatchlist() {
  const items = []
  let cursor = null
  do {
    const path = cursor ? `?cursor=${encodeURIComponent(cursor)}` : ''
    const page = await request(path)
    items.push(...page.items)
    cursor = page.has_more ? page.next_cursor : null
  } while (cursor)
  return items
}

export function saveWatchlistItem(id, entry) {
  return request(id ? `/${encodeURIComponent(id)}` : '', {
    method: id ? 'PUT' : 'POST',
    body: JSON.stringify(entry),
  })
}

export function searchWatchlistCatalog(queryOrOptions) {
  const options = typeof queryOrOptions === 'string'
    ? { query: queryOrOptions }
    : (queryOrOptions ?? {})
  const params = new URLSearchParams()
  if (options.query?.trim()) params.set('q', options.query.trim())
  if (options.kind && options.kind !== 'all') params.set('kind', options.kind)
  if (options.genre) params.set('genre', options.genre)
  if (options.yearFrom) params.set('year_from', String(options.yearFrom))
  if (options.yearTo) params.set('year_to', String(options.yearTo))
  if (options.minRating) params.set('min_rating', String(options.minRating))
  if (options.sort && options.sort !== 'relevance') params.set('sort', options.sort)
  if (options.page && options.page > 1) params.set('page', String(options.page))
  return request(`/search?${params.toString()}`)
}

export function loadWatchlistRecommendations(kindOrOptions = 'all') {
  const options = typeof kindOrOptions === 'string'
    ? { kind: kindOrOptions }
    : (kindOrOptions ?? {})
  const params = new URLSearchParams()
  params.set('kind', options.kind || 'all')
  if (options.page && options.page > 1) params.set('page', String(options.page))
  if (options.seed) params.set('seed', String(options.seed))
  return request(`/recommendations?${params.toString()}`)
}

function detectRegion() {
  if (typeof navigator === 'undefined') return null
  const locale = navigator.language || ''
  const match = locale.match(/[-_]([A-Za-z]{2})\b/)
  return match ? match[1].toUpperCase() : null
}

export function loadWatchlistDetails({ tmdbId, title, kind, region = detectRegion() }) {
  const params = new URLSearchParams()
  if (tmdbId) {
    params.set('tmdb_id', tmdbId)
  } else {
    if (title) params.set('title', title)
    if (kind) params.set('kind', kind)
  }
  if (region) params.set('region', region)
  return request(`/details?${params.toString()}`, { useCache: true })
}

export function loadWatchlistEntity(entityType, entityId) {
  return request(`/entity/${encodeURIComponent(entityType)}/${encodeURIComponent(entityId)}`, { useCache: true })
}

export function removeWatchlistItem(id) {
  return request(`/${encodeURIComponent(id)}`, { method: 'DELETE' })
}
