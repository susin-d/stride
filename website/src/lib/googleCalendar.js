import { apiRequest } from './request'
import { openOAuthPopup } from '../utils/popupOAuth'

const BASE_PATH = '/integrations/google-calendar'
const ERROR_MESSAGE = 'Google Calendar could not be connected.'
const TOKEN_MESSAGE = 'Sign in to connect Google Calendar.'

function request(path, options = {}) {
  return apiRequest(path, {
    basePath: BASE_PATH,
    errorMessage: ERROR_MESSAGE,
    missingTokenMessage: TOKEN_MESSAGE,
    ...options,
  })
}

export async function beginGoogleCalendarOAuth({ writeEnabled = true } = {}) {
  const query = writeEnabled ? '?write_enabled=true' : ''
  const { url } = await request(`/authorize${query}`)
  return openOAuthPopup(url, 'google-calendar-oauth')
}

export function loadGoogleCalendarData({ forceRefresh = false } = {}) {
  return request(forceRefresh ? '/data?force_refresh=true' : '/data', { useCache: !forceRefresh })
}

export function createGoogleCalendarEvent(payload) {
  return request('/events', {
    method: 'POST',
    body: JSON.stringify(payload),
    invalidate: [`${BASE_PATH}/data`],
  })
}

export function updateGoogleCalendarEvent(eventId, payload) {
  return request(`/events/${encodeURIComponent(eventId)}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
    invalidate: [`${BASE_PATH}/data`],
  })
}

export function deleteGoogleCalendarEvent(eventId, { calendarId = 'primary', accountId } = {}) {
  const params = new URLSearchParams({ calendar_id: calendarId })
  if (accountId) params.set('account_id', accountId)
  return request(`/events/${encodeURIComponent(eventId)}?${params}`, {
    method: 'DELETE',
    invalidate: [`${BASE_PATH}/data`],
  })
}

export function removeGoogleCalendarAccount(accountId) {
  return request(`/accounts/${encodeURIComponent(accountId)}`, { method: 'DELETE' })
}
