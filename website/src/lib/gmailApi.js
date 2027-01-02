import { apiRequest } from './request'
import { beginOAuthPopupFlow } from '../utils/popupOAuth'

const BASE_PATH = '/integrations/gmail'

function request(path, options = {}) {
  return apiRequest(`${BASE_PATH}${path}`, options)
}

export async function beginGmailOAuth() {
  const result = await beginOAuthPopupFlow(`${BASE_PATH}/authorize`, 'gmail-oauth', {
    authMessage: 'Sign in to connect Gmail.',
    errorMessage: 'Gmail could not be connected.',
  })
  return result
}

export function getGmailAccounts({ force = false } = {}) {
  return request('/accounts', { useCache: !force })
}

export function disconnectGmail(accountId) {
  const qs = accountId ? `?account_id=${encodeURIComponent(accountId)}` : ''
  return request(`/disconnect${qs}`, {
    method: 'POST',
    invalidate: [`${BASE_PATH}/accounts`],
  })
}

export function fetchGmailMessages({ maxResults = 50, pageToken, q, labelIds, accountId } = {}) {
  const params = new URLSearchParams()
  params.set('max_results', String(maxResults))
  if (pageToken) params.set('page_token', pageToken)
  if (q) params.set('q', q)
  if (accountId) params.set('account_id', accountId)
  if (Array.isArray(labelIds)) labelIds.forEach((l) => params.append('label_ids', l))
  return request(`/messages?${params}`, { useCache: false })
}

function accountQuery(accountId) {
  return accountId ? `?account_id=${encodeURIComponent(accountId)}` : ''
}

export function fetchGmailMessageBody(messageId, accountId) {
  return request(`/messages/${encodeURIComponent(messageId)}${accountQuery(accountId)}`)
}

export function sendGmailMessage(payload, accountId) {
  return request(`/send${accountQuery(accountId)}`, { method: 'POST', body: JSON.stringify(payload) })
}

export function forwardGmailMessage(messageId, payload, accountId) {
  return request(`/messages/${encodeURIComponent(messageId)}/forward${accountQuery(accountId)}`, {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function downloadGmailAttachment(messageId, attachmentId, accountId) {
  return request(
    `/messages/${encodeURIComponent(messageId)}/attachments/${encodeURIComponent(attachmentId)}${accountQuery(accountId)}`,
    { useCache: false },
  )
}

export function listGmailDrafts(accountId) {
  return request(`/drafts${accountQuery(accountId)}`, { useCache: false })
}

export function createGmailDraft(payload, accountId) {
  return request(`/drafts${accountQuery(accountId)}`, { method: 'POST', body: JSON.stringify(payload) })
}

export function updateGmailDraft(draftId, payload, accountId) {
  return request(`/drafts/${encodeURIComponent(draftId)}${accountQuery(accountId)}`, {
    method: 'PUT',
    body: JSON.stringify(payload),
  })
}

export function deleteGmailDraft(draftId, accountId) {
  return request(`/drafts/${encodeURIComponent(draftId)}${accountQuery(accountId)}`, { method: 'DELETE' })
}

export function sendGmailDraft(draftId, accountId) {
  return request(`/drafts/${encodeURIComponent(draftId)}/send${accountQuery(accountId)}`, { method: 'POST' })
}

export function modifyGmailMessage(messageId, payload, accountId) {
  return request(`/messages/${encodeURIComponent(messageId)}/modify${accountQuery(accountId)}`, {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function trashGmailMessage(messageId, accountId) {
  return request(`/messages/${encodeURIComponent(messageId)}/trash${accountQuery(accountId)}`, { method: 'POST' })
}

export function untrashGmailMessage(messageId, accountId) {
  return request(`/messages/${encodeURIComponent(messageId)}/untrash${accountQuery(accountId)}`, { method: 'POST' })
}

export function scheduleTodoFromGmail(payload) {
  return request('/schedule-todo', { method: 'POST', body: JSON.stringify(payload) })
}

export function scheduleEveFromGmail(payload) {
  return request('/schedule-eve', { method: 'POST', body: JSON.stringify(payload) })
}
