import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { apiRequest, clearRequestCache } from '../request'
import { invalidateWorkspaceCache } from '../workspaceCache'
import { AUTH_TOKEN_KEY } from '../storageKeys'

beforeEach(() => {
  vi.stubGlobal('window', { setTimeout, clearTimeout })
  vi.stubGlobal('navigator', { onLine: true })
  vi.stubGlobal('localStorage', { getItem: () => null, setItem: () => {} })
  clearRequestCache()
})

afterEach(() => vi.unstubAllGlobals())

it('rejects offline writes before sending them', async () => {
  const fetch = vi.fn()
  vi.stubGlobal('fetch', fetch)
  navigator.onLine = false
  await expect(apiRequest('/todos', { method: 'POST', authRequired: false })).rejects.toMatchObject({ category: 'offline' })
  expect(fetch).not.toHaveBeenCalled()
})

it('preserves HTTP status and validation detail while classifying the failure', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify({ detail: 'Check the title.' }), { status: 422 })))
  await expect(apiRequest('/todos', { method: 'POST', authRequired: false })).rejects.toMatchObject({
    category: 'validation', status: 422, message: 'Check the title.', detail: 'Check the title.',
  })
})

it('allows an explicit GET retry after a rejection', async () => {
  const fetch = vi.fn()
    .mockResolvedValueOnce(new Response(JSON.stringify({ detail: 'Forbidden' }), { status: 403 }))
    .mockResolvedValueOnce(new Response('[]'))
  vi.stubGlobal('fetch', fetch)
  await expect(apiRequest('/todos', { authRequired: false })).rejects.toMatchObject({ category: 'permission' })
  await expect(apiRequest('/todos', { authRequired: false })).resolves.toEqual([])
  expect(fetch).toHaveBeenCalledTimes(2)
})

it('does not cache a stale read when a mutation invalidates it before it resolves', async () => {
  let finishRead
  const fetch = vi.fn()
    .mockImplementationOnce(() => new Promise((resolve) => { finishRead = resolve }))
    .mockResolvedValueOnce(new Response(null, { status: 204 }))
    .mockResolvedValueOnce(new Response('[]'))
  vi.stubGlobal('fetch', fetch)
  const first = apiRequest('/todos', { authRequired: false })
  await apiRequest('/todos/1', { method: 'DELETE', invalidate: ['/todos'], authRequired: false })
  finishRead(new Response('[{"id":"1"}]'))
  await expect(first).resolves.toEqual([{ id: '1' }])
  await expect(apiRequest('/todos', { authRequired: false })).resolves.toEqual([])
  expect(fetch).toHaveBeenCalledTimes(3)
})

it('leaves the content type of file uploads to the browser', async () => {
  const fetch = vi.fn().mockImplementation(async () => new Response('[]'))
  vi.stubGlobal('fetch', fetch)
  const form = new FormData()
  form.append('file', new Blob(['BEGIN:VCALENDAR']), 'class.ics')
  await apiRequest('/scheduler/intake/quick-drop-file', { method: 'POST', body: form, authRequired: false })
  await apiRequest('/todos', { method: 'POST', body: '{}', authRequired: false })
  const contentTypes = fetch.mock.calls.map(([url, { method, headers, body }]) => (
    new Request(url, { method, headers, body }).headers.get('Content-Type')
  ))
  expect(contentTypes[0]).toMatch(/^multipart\/form-data; boundary=/)
  expect(contentTypes[1]).toBe('application/json')
})

it('loads workspace records again after they were changed elsewhere', async () => {
  const fetch = vi.fn().mockImplementation(async () => new Response('[]'))
  vi.stubGlobal('fetch', fetch)
  const paths = ['/todos', '/jobs?limit=20', '/dashboard-overview?limit=20', '/usage/summary']
  const loadAll = () => Promise.all(paths.map((path) => apiRequest(path, { authRequired: false })))
  await loadAll()
  invalidateWorkspaceCache()
  await loadAll()
  expect(fetch).toHaveBeenCalledTimes(paths.length + 3)
})

describe('switching accounts', () => {
  let token

  beforeEach(() => {
    token = 'first'
    vi.stubGlobal('window', { setTimeout, clearTimeout, dispatchEvent: vi.fn() })
    vi.stubGlobal('localStorage', {
      getItem: (key) => (key === AUTH_TOKEN_KEY ? token : null),
      setItem: () => {},
      removeItem: (key) => { if (key === AUTH_TOKEN_KEY) token = null },
    })
  })

  it('does not show what the other account loaded', async () => {
    vi.stubGlobal('fetch', vi.fn(async (_, { headers }) => new Response(JSON.stringify([headers.Authorization]))))
    await expect(apiRequest('/todos')).resolves.toEqual(['Bearer first'])
    token = 'second'
    await expect(apiRequest('/todos')).resolves.toEqual(['Bearer second'])
  })

  it('keeps the new session when the old one is refused late', async () => {
    let answer
    vi.stubGlobal('fetch', vi.fn(() => new Promise((resolve) => { answer = resolve })))
    const late = apiRequest('/todos')
    token = 'second'
    answer(new Response('{}', { status: 401 }))
    await expect(late).rejects.toMatchObject({ status: 401 })
    expect(token).toBe('second')
  })

  it('ends the session that is refused', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => new Response('{}', { status: 401 })))
    await expect(apiRequest('/todos')).rejects.toMatchObject({ status: 401 })
    expect(token).toBeNull()
  })
})

it('omits custom device headers on unauthenticated public GETs to avoid CORS preflight', async () => {
  const fetch = vi.fn().mockResolvedValue(new Response('[]'))
  vi.stubGlobal('fetch', fetch)
  await apiRequest('/contests?limit=20', { authRequired: false })
  const [, init] = fetch.mock.calls[0]
  expect(init.headers['X-Device-Id']).toBeUndefined()
  expect(init.headers['X-Device-Name']).toBeUndefined()
  expect(init.headers.Authorization).toBeUndefined()
})
