import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { listProviderModels } from '../aiModelsApi'
import { clearRequestCache } from '../request'
import { AUTH_TOKEN_KEY } from '../storageKeys'

const TYPED_KEY = 'sk-ant-typed-key-111'

let fetch
let localStorage
let sessionStorage

function fakeStorage(initial = {}) {
  const values = new Map(Object.entries(initial))
  return {
    getItem: (key) => values.get(key) ?? null,
    setItem: (key, value) => values.set(key, String(value)),
    removeItem: (key) => values.delete(key),
    dump: () => JSON.stringify([...values]),
  }
}

beforeEach(() => {
  localStorage = fakeStorage({ [AUTH_TOKEN_KEY]: 'session-token' })
  sessionStorage = fakeStorage()
  fetch = vi.fn(async () => new Response('{"models":[{"id":"claude-live"}]}'))
  vi.stubGlobal('window', { setTimeout, clearTimeout, localStorage, sessionStorage })
  vi.stubGlobal('navigator', { onLine: true })
  vi.stubGlobal('localStorage', localStorage)
  vi.stubGlobal('sessionStorage', sessionStorage)
  vi.stubGlobal('fetch', fetch)
  clearRequestCache()
})

afterEach(() => vi.unstubAllGlobals())

it('sends a typed key in the body and keeps it out of the URL and browser storage', async () => {
  await expect(listProviderModels('anthropic', TYPED_KEY)).resolves.toEqual({ models: [{ id: 'claude-live' }] })

  const [url, options] = fetch.mock.calls[0]
  expect(url).toMatch(/\/settings\/ai-models\/models\/anthropic$/)
  expect(options.method).toBe('POST')
  expect(JSON.parse(options.body)).toEqual({ api_key: TYPED_KEY })
  expect(localStorage.dump()).not.toContain(TYPED_KEY)
  expect(sessionStorage.dump()).not.toContain(TYPED_KEY)
})

it('does not reuse a typed-key answer for another key or for the saved key', async () => {
  await listProviderModels('anthropic', TYPED_KEY)
  await listProviderModels('anthropic', 'sk-ant-other-key-222')
  await listProviderModels('anthropic')
  expect(fetch).toHaveBeenCalledTimes(3)
})

it('lists models for the saved key with a cached GET', async () => {
  await listProviderModels('anthropic')
  await listProviderModels('anthropic')

  expect(fetch).toHaveBeenCalledTimes(1)
  const [url, options] = fetch.mock.calls[0]
  expect(url).toMatch(/\/settings\/ai-models\/models\/anthropic$/)
  expect(options.method ?? 'GET').toBe('GET')
  expect(options.body).toBeUndefined()
})
