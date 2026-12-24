import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const page = 'https://stride.example'
let stored
let listeners

function openPage(url) {
  const location = new URL(url)
  vi.stubGlobal('window', {
    location,
    history: { replaceState: vi.fn() },
    dispatchEvent: vi.fn(),
    addEventListener: (type, handler) => { listeners[type] = handler },
    setTimeout,
    clearTimeout,
  })
}

async function load(url) {
  openPage(url)
  vi.resetModules()
  return { ...(await import('../authApi')), ...(await import('../../app/appUtils')) }
}

beforeEach(() => {
  vi.useFakeTimers()
  stored = new Map()
  listeners = {}
  vi.stubGlobal('localStorage', {
    getItem: (key) => stored.get(key) ?? null,
    setItem: (key, value) => stored.set(key, value),
    removeItem: (key) => stored.delete(key),
  })
  vi.stubGlobal('navigator', { onLine: true, userAgent: '' })
  vi.stubGlobal('BroadcastChannel', undefined)
})

afterEach(() => {
  vi.unstubAllGlobals()
  vi.useRealTimers()
})

describe('login links', () => {
  it('logs in with the token that Google sign-in puts in the address', async () => {
    const { consumeAuthTokenFromHash, getStoredAuthToken } = await load(`${page}/#token=ey.a-b_c`)
    expect(consumeAuthTokenFromHash()).toBe(true)
    expect(getStoredAuthToken()).toBe('ey.a-b_c')
  })

  it.each(['#reset-token=abc', '#verify-email?token=abc', '#combine-account?token=abc', '?token=abc'])(
    'keeps the user logged in when opening %s',
    async (link) => {
      const { consumeAuthTokenFromHash, getStoredAuthToken, setStoredAuthToken } = await load(`${page}/${link}`)
      setStoredAuthToken('mine')
      expect(consumeAuthTokenFromHash()).toBe(false)
      expect(getStoredAuthToken()).toBe('mine')
    },
  )

  it.each([
    ['com.stride.app://auth?token=t1&uid=u#token=t1', 't1'],
    ['app.stride.workspace://auth#token=t2', 't2'],
    ['com.stride.app://auth?reset-token=no', null],
    ['not an address', null],
  ])('reads %s', async (url, token) => {
    const { consumeAuthTokenFromUrl, getStoredAuthToken } = await load(page)
    expect(consumeAuthTokenFromUrl(url)).toBe(token !== null)
    expect(getStoredAuthToken()).toBe(token)
  })
})

describe('password reset links', () => {
  it.each([
    ['#reset-token=abc', 'abc'],
    ['#reset_token=abc', 'abc'],
    ['?reset-token=abc', 'abc'],
    ['?token=abc', 'abc'],
    ['#token=abc', null],
    ['#verify-email?token=abc', null],
    ['', null],
  ])('reads %s', async (link, token) => {
    const { parseResetToken } = await load(`${page}/${link}`)
    expect(parseResetToken()).toBe(token)
  })
})

it('takes a login only from the API or this site', async () => {
  const { getStoredAuthToken, setupNativeOAuthListeners } = await load(page)
  setupNativeOAuthListeners()
  const send = (origin, token) => listeners.message({ origin, data: { type: 'STRIDE_AUTH_SUCCESS', data: { token } } })
  send('https://evil.example', 'theirs')
  expect(getStoredAuthToken()).toBeNull()
  send('http://127.0.0.1:8000', 'mine')
  expect(getStoredAuthToken()).toBe('mine')
})

it('signs out at once and tells the server', async () => {
  const fetch = vi.fn().mockResolvedValue(new Response(null, { status: 204 }))
  vi.stubGlobal('fetch', fetch)
  const { getStoredAuthToken, logout, setStoredAuthToken } = await load(page)
  setStoredAuthToken('mine')
  logout()
  expect(getStoredAuthToken()).toBeNull()
  await vi.waitFor(() => expect(fetch).toHaveBeenCalled())
  const [url, options] = fetch.mock.calls[0]
  expect(url).toMatch(/\/auth\/logout$/)
  expect(options.headers.Authorization).toBe('Bearer mine')
})
