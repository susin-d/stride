import { apiRequest } from './request'

const BASE_PATH = '/shares'

export function listOutgoingShares() {
  return apiRequest(BASE_PATH, { errorMessage: 'Could not load shares.' })
}

export function listIncomingShares() {
  return apiRequest(`${BASE_PATH}/incoming`, { errorMessage: 'Could not load shared items.' })
}

export function createShare(payload) {
  return apiRequest(BASE_PATH, {
    method: 'POST',
    body: JSON.stringify(payload),
    invalidate: [BASE_PATH],
  })
}

export function revokeShare(shareId) {
  return apiRequest(`${BASE_PATH}/${encodeURIComponent(shareId)}`, {
    method: 'DELETE',
    invalidate: [BASE_PATH],
  })
}

export function loadPublicShare(token) {
  return apiRequest(`${BASE_PATH}/public/${encodeURIComponent(token)}`, { auth: false })
}
