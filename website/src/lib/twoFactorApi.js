import { apiRequest } from './request'

const BASE_PATH = '/auth/2fa'

export function getTwoFactorStatus() {
  return apiRequest(`${BASE_PATH}/status`, { useCache: false })
}

export function setupTwoFactor() {
  return apiRequest(`${BASE_PATH}/setup`, { method: 'POST' })
}

export function enableTwoFactor(code) {
  return apiRequest(`${BASE_PATH}/enable`, { method: 'POST', body: JSON.stringify({ code }) })
}

export function verifyTwoFactor(code) {
  return apiRequest(`${BASE_PATH}/verify`, { method: 'POST', body: JSON.stringify({ code }) })
}

export function disableTwoFactor(code) {
  return apiRequest(`${BASE_PATH}/disable`, { method: 'POST', body: JSON.stringify({ code }) })
}
