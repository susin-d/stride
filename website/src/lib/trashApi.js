import { apiRequest } from './request'
import { invalidateWorkspaceCache } from './workspaceCache'

const BASE_PATH = '/trash'

function request(path = '', options = {}) {
  return apiRequest(path, {
    basePath: BASE_PATH,
    errorMessage: 'Trash is unavailable right now.',
    missingTokenMessage: 'Sign in to view your trash.',
    ...options,
  })
}

export function mapTrashItemFromApi(item) {
  return {
    id: item.id,
    kind: item.kind,
    title: item.title,
    subtitle: item.subtitle || '',
    deletedAt: item.deleted_at,
    expiresAt: item.expires_at,
    daysRemaining: item.days_remaining,
  }
}

export async function loadTrash({ kind = '', query = '' } = {}) {
  const params = new URLSearchParams()
  if (kind && kind !== 'all') params.set('kind', kind)
  if (query.trim()) params.set('q', query.trim())
  const suffix = params.toString() ? `?${params}` : ''
  const data = await request(suffix)
  return {
    items: (data.items ?? []).map(mapTrashItemFromApi),
    counts: data.counts ?? {},
    total: data.total ?? 0,
    retentionDays: data.retention_days ?? 30,
  }
}

export async function restoreTrashItem(kind, recordId) {
  const res = await request(`/${encodeURIComponent(kind)}/${encodeURIComponent(recordId)}/restore`, {
    method: 'POST',
    invalidate: [BASE_PATH],
  })
  invalidateWorkspaceCache()
  return res
}

export async function purgeTrashItem(kind, recordId) {
  await request(`/${encodeURIComponent(kind)}/${encodeURIComponent(recordId)}`, {
    method: 'DELETE',
    invalidate: [BASE_PATH],
  })
}

export async function emptyTrash(kind = '') {
  const suffix = kind && kind !== 'all' ? `?kind=${encodeURIComponent(kind)}` : ''
  const res = await request(suffix, {
    method: 'DELETE',
    invalidate: [BASE_PATH],
  })
  return res?.purged ?? 0
}
