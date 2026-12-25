import { apiRequest } from './request'

const BASE_PATH = '/links'
// The progress of a project follows from the tasks linked to it
const CHANGED_PATHS = [BASE_PATH, '/projects', '/dashboard-overview']

function request(path = '', options = {}) {
  return apiRequest(path, {
    basePath: BASE_PATH,
    errorMessage: 'Links are unavailable right now.',
    missingTokenMessage: 'Sign in to link your records.',
    useCache: false,
    ...options,
  })
}

const toRef = ({ kind, id }) => ({ kind, id })

function mapRecordFromApi(record) {
  return {
    kind: record.kind,
    id: record.id,
    title: record.title,
    detail: record.detail,
    date: record.date ?? null,
    done: record.done,
    linkId: record.link_id ?? null,
    reason: record.reason ?? null,
  }
}

export async function loadLinkedRecords({ kind, id }) {
  const linked = await request(`?${new URLSearchParams({ kind, record_id: id })}`)
  return linked.map(mapRecordFromApi)
}

export async function searchLinkableRecords(text) {
  const found = await request(`/search?${new URLSearchParams({ q: text })}`)
  return found.map(mapRecordFromApi)
}

export function linkRecords(first, second) {
  return request('', {
    method: 'POST',
    invalidate: CHANGED_PATHS,
    body: JSON.stringify({ first: toRef(first), second: toRef(second) }),
  })
}

export function unlinkRecords(linkId) {
  return request(`/${encodeURIComponent(linkId)}`, { method: 'DELETE', invalidate: CHANGED_PATHS })
}
