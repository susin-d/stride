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

export function loadWatchlistDetails({ tmdbId, title, kind }) {
  const params = new URLSearchParams()
  if (tmdbId) {
    params.set('tmdb_id', tmdbId)
  } else {
    if (title) params.set('title', title)
    if (kind) params.set('kind', kind)
  }
  return request(`/details?${params.toString()}`, { useCache: true })
}

export function removeWatchlistItem(id) {
  return request(`/${encodeURIComponent(id)}`, { method: 'DELETE' })
}
