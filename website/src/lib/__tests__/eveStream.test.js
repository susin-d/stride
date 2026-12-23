import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { DETACHED, resumeEveStream, streamEveMessage } from '../eveStream'

vi.mock('../authApi', () => ({ getStoredAuthToken: () => 'token' }))

const frame = (event) => `data: ${typeof event === 'string' ? event : JSON.stringify(event)}\n\n`

function sse(events, { hang = false } = {}) {
  return new Response(new ReadableStream({
    start(controller) {
      controller.enqueue(new TextEncoder().encode(events.map(frame).join('')))
      if (!hang) controller.close()
    },
  }))
}

const session = { type: 'session', session_id: 's1' }
const delta = (text) => ({ type: 'delta', text })
let fetchMock

beforeEach(() => {
  fetchMock = vi.fn()
  vi.stubGlobal('fetch', fetchMock)
  vi.stubGlobal('window', { setTimeout: (callback) => setTimeout(callback, 0), clearTimeout })
})
afterEach(() => vi.unstubAllGlobals())

it('rejoins after the last received event when the connection drops', async () => {
  fetchMock
    .mockResolvedValueOnce(sse([session, delta('Hel')]))
    .mockResolvedValueOnce(sse([delta('lo'), { type: 'done', message: 'Hello' }, '[DONE]']))
  let text = ''
  const onDone = vi.fn()
  await streamEveMessage({ messages: [], onDelta: (part) => { text += part }, onDone })
  expect(text).toBe('Hello')
  expect(onDone).toHaveBeenCalledOnce()
  expect(fetchMock.mock.calls[1][0]).toMatch(/\/eve\/chat\/stream\/s1\?after=2$/)
})

it('does not retry an error reported by the server', async () => {
  fetchMock.mockResolvedValueOnce(sse([session, { type: 'error', detail: 'Rate limited', code: 'rate_limit' }]))
  await expect(streamEveMessage({ messages: [] })).rejects.toMatchObject({ code: 'rate_limit', message: 'Rate limited' })
  expect(fetchMock).toHaveBeenCalledOnce()
})

it('resolves false when no reply is running', async () => {
  fetchMock.mockResolvedValueOnce(new Response('{"detail":"none"}', { status: 404 }))
  await expect(resumeEveStream({ sessionId: 's1' })).resolves.toBe(false)
})

it.each([
  ['stops the reply on the server when the user stops it', undefined, 2],
  ['leaves the reply running when the reader detaches', DETACHED, 1],
])('%s', async (_name, reason, expectedCalls) => {
  fetchMock.mockResolvedValueOnce(sse([session, delta('Hi')], { hang: true })).mockResolvedValue(new Response(null, { status: 204 }))
  const controller = new AbortController()
  const reply = streamEveMessage({ messages: [], signal: controller.signal, onDelta: () => controller.abort(reason) })
  await expect(reply).rejects.toMatchObject({ aborted: true, detached: reason === DETACHED })
  expect(fetchMock).toHaveBeenCalledTimes(expectedCalls)
  if (expectedCalls === 2) expect(fetchMock.mock.calls[1][0]).toMatch(/\/eve\/chat\/stream\/s1\/stop$/)
})
