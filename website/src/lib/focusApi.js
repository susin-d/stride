import { apiRequest } from './request'

const BASE_PATH = '/focus'

function request(path = '', options = {}) {
  return apiRequest(path, {
    basePath: BASE_PATH,
    errorMessage: 'Focus timer is unavailable right now.',
    missingTokenMessage: 'Sign in to use the focus timer.',
    ...options,
  })
}

export function startFocusSession({ title = 'Focus session', plannedMinutes = 25, todoId = null, blockId = null } = {}) {
  return request('/start', {
    method: 'POST',
    body: JSON.stringify({
      title,
      planned_minutes: plannedMinutes,
      todo_id: todoId,
      block_id: blockId,
    }),
  })
}

export function completeFocusSession(sessionId, { actualMinutes, notes = '' } = {}) {
  return request(`/${encodeURIComponent(sessionId)}/complete`, {
    method: 'POST',
    invalidate: ['/todos', '/focus'],
    body: JSON.stringify({
      ...(actualMinutes != null ? { actual_minutes: actualMinutes } : {}),
      notes,
    }),
  })
}

export function loadFocusSessions(limit = 50) {
  return request(`/sessions?limit=${limit}`)
}

export function loadFocusStats() {
  return request('/stats')
}
