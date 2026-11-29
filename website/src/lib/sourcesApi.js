import { apiRequest } from './request'

const BASE_PATH = '/scheduler/sources'
const ERROR_MESSAGE = 'The sources service is unavailable.'
const TOKEN_MESSAGE = 'Sign in to manage scheduler sources.'

function request(path = '', options = {}) {
  return apiRequest(path, {
    basePath: BASE_PATH,
    errorMessage: ERROR_MESSAGE,
    missingTokenMessage: TOKEN_MESSAGE,
    ...options,
  })
}

export function listSchedulerSources() {
  return request()
}

export function createSchedulerSource(payload) {
  return request('', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function updateSchedulerSource(sourceId, changes) {
  return request(`/${encodeURIComponent(sourceId)}`, {
    method: 'PATCH',
    body: JSON.stringify(changes),
  })
}

export function syncSchedulerSource(sourceId) {
  return request(`/${encodeURIComponent(sourceId)}/sync`, {
    method: 'POST',
  })
}

export function deleteSchedulerSource(sourceId) {
  return request(`/${encodeURIComponent(sourceId)}`, {
    method: 'DELETE',
  })
}
