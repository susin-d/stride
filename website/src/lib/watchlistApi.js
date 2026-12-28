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

export function searchWatchlistCatalog(query) {
  return request(`/search?q=${encodeURIComponent(query)}`)
}

export function loadWatchlistRecommendations(kind = 'all') {
  return request(`/recommendations?kind=${encodeURIComponent(kind)}`)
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

export function removeWatchlistItem(id) {
  return request(`/${encodeURIComponent(id)}`, { method: 'DELETE' })
}
