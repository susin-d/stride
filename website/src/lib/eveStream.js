import { API_URL, fetchWithTimeout } from './request'
import { getStoredAuthToken } from './authApi'

const TOKEN_MESSAGE = 'Sign in to use Eve.'
const STREAM_TIMEOUT_MS = 120_000
const MAX_RECONNECTS = 5
const RECONNECT_DELAY_MS = 800

/** Abort reason for a reader that stops listening while the reply keeps running on the server. */
export const DETACHED = 'eve-stream-detached'

// One reader per chat: a newer one takes over so actions never run twice.
const readers = new Map()

function formatStreamDetail(detail, fallback) {
  if (!detail) return fallback
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    const hasEmptyContent = detail.some((e) => e?.type === 'string_too_short' && Array.isArray(e.loc) && e.loc.includes('content'))
    if (hasEmptyContent) return 'A message was empty and could not be sent. Please write a message and try again.'
    return detail.map((e) => (e && typeof e === 'object' && typeof e.msg === 'string' ? (Array.isArray(e.loc) ? `${e.loc.slice(1).join('.')}: ${e.msg}` : e.msg) : JSON.stringify(e))).join('; ') || fallback
  }
  return typeof detail.msg === 'string' ? detail.msg : JSON.stringify(detail)
}

/** Error reported by the server itself, so retrying the connection cannot help. */
function serverError(message, { code, status, retryAfter }) {
  return Object.assign(new Error(message), { code, status, retryAfter, fromServer: true })
}

const STATUS_CODES = { 401: 'auth', 404: 'model_not_found', 429: 'rate_limit' }

async function openStream(path, { method = 'GET', body, signal, failureMessage }) {
  const token = getStoredAuthToken()
  if (!token) throw new Error(TOKEN_MESSAGE)
  // Raw fetch: server-sent events need the response body as a stream
  const response = await fetchWithTimeout(
    `${API_URL}${path}`,
    {
      method,
      headers: {
        Authorization: `Bearer ${token}`,
        Accept: 'text/event-stream',
        ...(body ? { 'Content-Type': 'application/json' } : {}),
      },
      body: body ? JSON.stringify(body) : undefined,
      signal,
    },
    STREAM_TIMEOUT_MS,
  )
  if (!response.ok) {
    const failure = await response.json().catch(() => null)
    throw serverError(formatStreamDetail(failure?.detail, failureMessage), {
      status: response.status,
      code: STATUS_CODES[response.status],
    })
  }
  if (!response.body) throw new Error('Streaming is not supported by this browser.')
  return response
}

/** Reads events until the end marker. Resolves false when the connection closed before it. */
async function readEvents(response, signal, onEvent) {
  const reader = response.body.getReader()
  const cancel = () => reader.cancel().catch(() => {})
  signal?.addEventListener('abort', cancel, { once: true })
  const decoder = new TextDecoder()
  let buffer = ''
  try {
    for (;;) {
      signal?.throwIfAborted()
      const { value, done } = await reader.read()
      signal?.throwIfAborted()
      if (done) return false
      buffer += decoder.decode(value, { stream: true })
      const frames = buffer.split('\n\n')
      buffer = frames.pop()
      for (const frame of frames) {
        const data = frame.split('\n').find((line) => line.startsWith('data:'))?.slice(5).trim()
        if (data === '[DONE]') return true
        if (data) onEvent(JSON.parse(data))
      }
    }
  } finally {
    signal?.removeEventListener('abort', cancel)
    cancel()
  }
}

function throwIfErrorEvent(event, fallback) {
  if (event.type !== 'error') return
  throw serverError(formatStreamDetail(event.detail, fallback), {
    code: event.code || 'provider_error',
    status: event.status || 502,
    retryAfter: event.retry_after,
  })
}

const chatStreamPath = (sessionId) => `/eve/chat/stream/${encodeURIComponent(sessionId)}`

function requestStop(sessionId) {
  const token = getStoredAuthToken()
  fetchWithTimeout(`${API_URL}${chatStreamPath(sessionId)}/stop`, {
    method: 'POST',
    headers: { Authorization: `Bearer ${token}` },
  }).catch((error) => console.warn('Could not stop Eve on the server:', error))
}

const wait = (ms) => new Promise((resolve) => { window.setTimeout(resolve, ms) })

/**
 * Follows one reply to its end. If the connection drops, it rejoins the same
 * reply after the last event received.
 *
 * Handlers: onSession(id), onDelta(text), onThinking(text),
 * onToolStart(name, args, callId), onToolEnd(name, output, callId),
 * onDone({ message, steps, changed_resources, actions, session_id }).
 */
async function followReply(open, knownSessionId, { signal: outerSignal, ...handlers }) {
  const controller = new AbortController()
  const { signal } = controller
  const forwardAbort = () => controller.abort(outerSignal.reason)
  if (outerSignal?.aborted) forwardAbort()
  outerSignal?.addEventListener('abort', forwardAbort, { once: true })

  let sessionId = null
  let received = 0
  let failures = 0

  const claim = (id) => {
    sessionId = id
    if (readers.get(id) !== controller) readers.get(id)?.abort(DETACHED)
    readers.set(id, controller)
  }

  const onEvent = (event) => {
    received += 1
    failures = 0
    throwIfErrorEvent(event, 'Eve response failed mid-stream.')
    if (event.type === 'session') {
      claim(event.session_id)
      handlers.onSession?.(event.session_id)
    } else if (event.type === 'delta') {
      if (event.text) handlers.onDelta?.(event.text)
    } else if (event.type === 'thinking') {
      if (event.text) handlers.onThinking?.(event.text)
    } else if (event.type === 'tool_start') {
      handlers.onToolStart?.(event.name, event.arguments, event.call_id)
    } else if (event.type === 'tool_end') {
      handlers.onToolEnd?.(event.name, event.output, event.call_id)
    } else if (event.type === 'done') {
      handlers.onDone?.(event)
    }
  }

  if (knownSessionId) claim(knownSessionId)
  let connect = () => open(signal)
  try {
    for (;;) {
      try {
        if (await readEvents(await connect(), signal, onEvent)) return
        throw new Error('The connection to Eve was lost.')
      } catch (error) {
        const canRejoin = !signal.aborted && !error.fromServer && sessionId && received > 0
        if (!canRejoin || failures >= MAX_RECONNECTS) throw error
        failures += 1
        await wait(RECONNECT_DELAY_MS * failures)
        connect = () => openStream(`${chatStreamPath(sessionId)}?after=${received}`, {
          signal,
          failureMessage: 'Eve response was interrupted.',
        })
      }
    }
  } catch (error) {
    if (signal.aborted) {
      const detached = signal.reason === DETACHED
      if (!detached && sessionId) requestStop(sessionId)
      throw Object.assign(new Error('Eve response was stopped.'), { aborted: true, detached })
    }
    throw error
  } finally {
    outerSignal?.removeEventListener('abort', forwardAbort)
    if (readers.get(sessionId) === controller) readers.delete(sessionId)
  }
}

/** Sends a chat turn and streams the reply (`POST /eve/chat/stream`). */
export function streamEveMessage({ messages, sessionId, skillId = null, isTemporary = false, modelSelection = null, pageContext = null, ...handlers }) {
  const model = modelSelection?.provider && modelSelection?.model
    ? { provider: modelSelection.provider, model: modelSelection.model }
    : {}
  const open = (signal) => openStream('/eve/chat/stream', {
    method: 'POST',
    body: {
      messages,
      session_id: sessionId ?? null,
      ...(skillId ? { skill_id: skillId } : {}),
      ...(isTemporary ? { temporary: true } : {}),
      ...(pageContext ? { page_context: pageContext } : {}),
      ...model,
    },
    signal,
    failureMessage: 'Eve stream could not be started.',
  })
  return followReply(open, null, handlers)
}

/**
 * Rejoins a reply that is still running, from its first event.
 * Resolves false when nothing is running for that chat.
 * `onOpen` runs once the reply is found, before any event is handled.
 */
export async function resumeEveStream({ sessionId, onOpen, ...handlers }) {
  let opened = false
  try {
    await followReply(async (signal) => {
      const response = await openStream(chatStreamPath(sessionId), {
        signal,
        failureMessage: 'Eve response could not be resumed.',
      })
      await onOpen?.()
      opened = true
      return response
    }, sessionId, handlers)
    return true
  } catch (error) {
    if (!opened && error.status === 404) return false
    throw error
  }
}

/**
 * Low-latency voice turn (`POST /eve/voice/stream`): `delta` text plus one
 * `audio` event per sentence. Provider 'browser' means speak `text` locally.
 */
export async function streamEveVoice({ messages, sessionId, signal, onDelta, onAudio, onDone }) {
  const response = await openStream('/eve/voice/stream', {
    method: 'POST',
    body: { messages, session_id: sessionId ?? null },
    signal,
    failureMessage: 'Eve voice stream could not be started.',
  })
  await readEvents(response, signal, (event) => {
    throwIfErrorEvent(event, 'Eve voice failed mid-stream.')
    if (event.type === 'delta' && event.text) onDelta?.(event.text)
    else if (event.type === 'audio') onAudio?.(event)
    else if (event.type === 'done') onDone?.(event)
  })
}
