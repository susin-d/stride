import { apiRequest, invalidateCacheForPath } from './request'

export function getUiPreferences() {
  return apiRequest('/ui/preferences', { method: 'GET' })
}

export function getUiHistory() {
  return apiRequest('/ui/preferences/history', { method: 'GET' })
}

export function resetUiPreferences(page = null, version = null) {
  return apiRequest('/ui/preferences/reset', {
    method: 'POST',
    body: JSON.stringify({ page, version }),
  }).then((res) => {
    invalidateCacheForPath('/ui/preferences')
    return res
  })
}

export function restoreUiVersion(version) {
  return apiRequest('/ui/preferences/restore', {
    method: 'POST',
    body: JSON.stringify({ version }),
  }).then((res) => {
    invalidateCacheForPath('/ui/preferences')
    return res
  })
}

export function deleteUiHistoryVersion(version) {
  return apiRequest(`/ui/preferences/history/${encodeURIComponent(version)}`, {
    method: 'DELETE',
  }).then((res) => {
    invalidateCacheForPath('/ui/preferences')
    return res
  })
}

export function clearUiPreferences() {
  return apiRequest('/ui/preferences', { method: 'DELETE' }).then((res) => {
    invalidateCacheForPath('/ui/preferences')
    return res
  })
}
