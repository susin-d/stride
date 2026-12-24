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

export function fetchSchedulerOverview(startIso, endIso) {
  const params = new URLSearchParams()
  if (startIso) params.set('start', startIso)
  if (endIso) params.set('end', endIso)
  const qs = params.toString() ? `?${params.toString()}` : ''
  return request(`/overview${qs}`, { useCache: false })
}

export function createTimetableBlock(payload) {
  return request('/blocks', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function updateTimetableBlock(blockId, changes) {
  return request(`/blocks/${encodeURIComponent(blockId)}`, {
    method: 'PATCH',
    body: JSON.stringify(changes),
  })
}

export function deleteTimetableBlock(blockId) {
  return request(`/blocks/${encodeURIComponent(blockId)}`, {
    method: 'DELETE',
  })
}

export function autoPlanSchedule(payload = {}) {
  return request('/plan', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function rebalanceSchedule(days = 7) {
  return request(`/rebalance?days=${encodeURIComponent(days)}`, {
    method: 'POST',
  })
}

export function fetchSchedulerPreferences() {
  return request('/preferences')
}

export function saveSchedulerPreferences(prefs) {
  return request('/preferences', {
    method: 'PUT',
    body: JSON.stringify(prefs),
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
  })
}

export function quickDropFile(file, autoApply = null) {
  const form = new FormData()
  form.append('file', file)
  if (autoApply !== null) form.append('auto_apply', String(autoApply))
  return request('/intake/quick-drop-file', {
    method: 'POST',
    body: form,
  })
}

export function approveIntakeItem(itemId, overrides = {}) {
  return request(`/intake/${encodeURIComponent(itemId)}/approve`, {
    method: 'POST',
    body: JSON.stringify(overrides),
  })
}

export function dismissIntakeItem(itemId) {
  return request(`/intake/${encodeURIComponent(itemId)}/dismiss`, {
    method: 'POST',
  })
}

export function syncAllIntakeSources() {
  return request('/intake/sync-all', { method: 'POST' })
}
