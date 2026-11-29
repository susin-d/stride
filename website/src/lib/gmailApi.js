import { apiRequest } from './request'
import { beginOAuthPopupFlow } from '../utils/popupOAuth'

const BASE_PATH = '/integrations/gmail'

function request(path, options = {}) {
  return apiRequest(`${BASE_PATH}${path}`, options)
}

export function beginGmailOAuth() {
  return beginOAuthPopupFlow(`${BASE_PATH}/authorize`, 'gmail-oauth', {
    authMessage: 'Sign in to connect Gmail.',
    errorMessage: 'Gmail could not be connected.',
  })
}

export function getGmailAccounts() {
  return request('/accounts')
}

export function disconnectGmail(accountId) {
  const qs = accountId ? `?account_id=${encodeURIComponent(accountId)}` : ''
  return request(`/disconnect${qs}`, { method: 'POST' })
}

export function fetchGmailMessages({ maxResults = 50, pageToken, q, labelIds } = {}) {
  const params = new URLSearchParams()
  params.set('max_results', String(maxResults))
  if (pageToken) params.set('page_token', pageToken)
  if (q) params.set('q', q)
  if (Array.isArray(labelIds)) labelIds.forEach((l) => params.append('label_ids', l))
  return request(`/messages?${params}`)
}

export function fetchGmailMessageBody(messageId) {
  return request(`/messages/${encodeURIComponent(messageId)}`)
}

export function sendGmailMessage(payload) {
  return request('/send', { method: 'POST', body: JSON.stringify(payload) })
}

export function modifyGmailMessage(messageId, payload) {
  return request(`/messages/${encodeURIComponent(messageId)}/modify`, {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function trashGmailMessage(messageId) {
  return request(`/messages/${encodeURIComponent(messageId)}/trash`, { method: 'POST' })
}

export function fetchGmailLabels() {
  return request('/labels')
}

export function scheduleTodoFromGmail(payload) {
  return request('/schedule-todo', { method: 'POST', body: JSON.stringify(payload) })
}

export function scheduleEveFromGmail(payload) {
  return request('/schedule-eve', { method: 'POST', body: JSON.stringify(payload) })
}
