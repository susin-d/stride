import { apiRequest, API_URL } from './request'

export { resumeEveStream, streamEveMessage, streamEveVoice } from './eveStream'

const ERROR_MESSAGE = 'Eve is unavailable right now.'
const TOKEN_MESSAGE = 'Sign in to use Eve.'

function request(path, options = {}) {
  return apiRequest(path, {
    errorMessage: ERROR_MESSAGE,
    missingTokenMessage: TOKEN_MESSAGE,
    notFoundMessage: `Eve endpoint not found (404). Please ensure the backend server at ${API_URL} is updated and running.`,
    ...options,
  })
}

export function sendEveMessage(messages, sessionId, modelSelection = null, pageContext = null) {
  const body = {
    messages,
    session_id: sessionId ?? null,
    ...(pageContext ? { page_context: pageContext } : {}),
  }
  if (modelSelection?.provider && modelSelection?.model) {
    body.provider = modelSelection.provider
    body.model = modelSelection.model
  }
  return request('/eve/chat', {
    method: 'POST',
    body: JSON.stringify(body),
    timeoutMs: 60_000,
  })
}

export function listEveSessions() {
  return request('/eve/sessions', { useCache: false }) // changes with every message, rename and pin
}

export function createEveSession(messages) {
  return request('/eve/sessions', {
    method: 'POST',
    body: JSON.stringify({ messages }),
  })
}

export function getEveSession(sessionId) {
  return request(`/eve/sessions/${encodeURIComponent(sessionId)}`, { useCache: false })
}

export function searchEveSessions(text) {
  return request(`/eve/sessions/search?q=${encodeURIComponent(text)}`, { useCache: false })
}

/** Renames (`title`) or pins (`pinned`) a chat. */
export function updateEveSession(sessionId, changes) {
  return request(`/eve/sessions/${encodeURIComponent(sessionId)}`, { method: 'PATCH', body: JSON.stringify(changes) })
}

export function getEveInstructions() {
  return request('/settings/eve-instructions', { useCache: false })
}

export function saveEveInstructions(instructions) {
  return request('/settings/eve-instructions', { method: 'PUT', body: JSON.stringify(instructions) })
}

export function deleteEveSession(sessionId) {
  return request(`/eve/sessions/${encodeURIComponent(sessionId)}`, { method: 'DELETE' })
}

export function listEveMemories() {
  return request('/eve/memories')
}

export function createEveMemory(content) {
  return request('/eve/memories', {
    method: 'POST',
    body: JSON.stringify({ content }),
  })
}

export function deleteEveMemory(memoryId) {
  return request(`/eve/memories/${encodeURIComponent(memoryId)}`, { method: 'DELETE' })
}
