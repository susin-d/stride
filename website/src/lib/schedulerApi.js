import { apiRequest } from './request'

const BASE_PATH = '/scheduler'
const ERROR_MESSAGE = 'The scheduler service is unavailable.'
const TOKEN_MESSAGE = 'Sign in to access your AI scheduler.'

function request(path = '', options = {}) {
  return apiRequest(path, {
    basePath: BASE_PATH,
    errorMessage: ERROR_MESSAGE,
    missingTokenMessage: TOKEN_MESSAGE,
    ...options,
  })
}

const SCHEDULER_INVALIDATE = ['/scheduler/overview', '/scheduler/intake', '/todos', '/dashboard-overview']

export function fetchSchedulerOverview(startIso, endIso, { includeIntake = true, force = false } = {}) {
  const params = new URLSearchParams()
  if (startIso) params.set('start', startIso)
  if (endIso) params.set('end', endIso)
  if (includeIntake) params.set('include_intake', 'true')
  const qs = params.toString() ? `?${params.toString()}` : ''
  return request(`/overview${qs}`, {
    useCacheTtl: force ? 0 : 15_000,
    persistCache: true,
  })
}

export function createTimetableBlock(payload) {
  return request('/blocks', {
    method: 'POST',
    body: JSON.stringify(payload),
    invalidate: SCHEDULER_INVALIDATE,
  })
}

export function updateTimetableBlock(blockId, changes) {
  return request(`/blocks/${encodeURIComponent(blockId)}`, {
    method: 'PATCH',
    body: JSON.stringify(changes),
    invalidate: SCHEDULER_INVALIDATE,
  })
}

export function deleteTimetableBlock(blockId) {
  return request(`/blocks/${encodeURIComponent(blockId)}`, {
    method: 'DELETE',
    invalidate: SCHEDULER_INVALIDATE,
  })
}

export function autoPlanSchedule(payload = {}) {
  return request('/plan', {
    method: 'POST',
    body: JSON.stringify(payload),
    invalidate: payload.dry_run ? [] : SCHEDULER_INVALIDATE,
  })
}

export function rebalanceSchedule(days = 7) {
  return request(`/rebalance?days=${encodeURIComponent(days)}`, {
    method: 'POST',
    invalidate: SCHEDULER_INVALIDATE,
  })
}

export function fetchSchedulerPreferences() {
  return request('/preferences')
}

export function saveSchedulerPreferences(prefs) {
  return request('/preferences', {
    method: 'PUT',
    body: JSON.stringify(prefs),
    invalidate: ['/scheduler/preferences', '/scheduler/overview', '/bootstrap'],
  })
}

/** Times in messages and working hours are read in this zone, so it is saved unless the user has one. */
export async function saveTimezoneIfUnset(timezone) {
  const preferences = await fetchSchedulerPreferences()
  if (preferences.timezone) return
  await saveSchedulerPreferences({ ...preferences, timezone })
}

export function fetchIntakeItems(status = 'pending') {
  const qs = status ? `?status=${encodeURIComponent(status)}` : ''
  return request(`/intake${qs}`, { useCache: false })
}

export function quickDropText(text, sourceLabel = 'Quick Drop', autoApply = null) {
  return request('/intake/quick-drop', {
    method: 'POST',
    body: JSON.stringify({ text, source_label: sourceLabel, auto_apply: autoApply }),
    invalidate: SCHEDULER_INVALIDATE,
  })
}

export function quickDropFile(file, autoApply = null) {
  const form = new FormData()
  form.append('file', file)
  if (autoApply !== null) form.append('auto_apply', String(autoApply))
  return request('/intake/quick-drop-file', {
    method: 'POST',
    body: form,
    invalidate: SCHEDULER_INVALIDATE,
  })
}

export function approveIntakeItem(itemId, overrides = {}) {
  return request(`/intake/${encodeURIComponent(itemId)}/approve`, {
    method: 'POST',
    body: JSON.stringify(overrides),
    invalidate: SCHEDULER_INVALIDATE,
  })
}

export function dismissIntakeItem(itemId) {
  return request(`/intake/${encodeURIComponent(itemId)}/dismiss`, {
    method: 'POST',
    invalidate: SCHEDULER_INVALIDATE,
  })
}

export function syncAllIntakeSources() {
  return request('/intake/sync-all', { method: 'POST', invalidate: SCHEDULER_INVALIDATE })
}
