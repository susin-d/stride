import { clearAuthSession, getDeviceId, getDeviceName, getStoredAuthToken } from './authStorage'
import { clearSessionSnapshots, readSessionSnapshot, writeSessionSnapshot } from './sessionCache'

export const API_URL = import.meta.env.VITE_API_URL ?? 'http://127.0.0.1:8000/api/v1'

export function getWsBase() {
  // Single shared http(s)→ws(s) derivation for WebSocket clients (ADR 0046).
  // WS endpoints live at /ws/* directly on the server, without the /api/v1 prefix.
  if (API_URL.startsWith('http://') || API_URL.startsWith('https://')) {
    return API_URL.replace(/^http/, 'ws').replace(/\/api\/v1\/?$/, '')
  }
  if (typeof window !== 'undefined' && window.location) {
    const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    return `${proto}//${window.location.host}`
  }
  return ''
}

// Warn if prod build points to localhost (common Vercel mis-config)
if (typeof window !== 'undefined' && import.meta.env.PROD && API_URL.includes('127.0.0.1')) {
  console.warn('[Stride] VITE_API_URL is localhost in production — set Vercel env to https://api.stride.susindran.in/api/v1')
}
if (typeof window !== 'undefined' && import.meta.env.PROD && API_URL.startsWith('http://')) {
  console.warn('[Stride] VITE_API_URL should be https:// in production, got', API_URL)
}

const DEFAULT_REQUEST_TIMEOUT_MS = 30_000
const DEFAULT_RETRIES_FOR_IDEMPOTENT = 2

function requestError(message, category, properties) {
  return Object.assign(new Error(message), { category, ...properties })
}

function categoryForStatus(status) {
  if (status === 401) return 'authentication'
  if (status === 403) return 'permission'
  if (status === 404) return 'missing'
  if (status === 409) return 'conflict'
  if (status === 429) return 'rate-limit'
  if (status >= 500) return 'service'
  return 'validation'
}

function formatErrorDetail(detail, fallback) {
  if (!detail) return fallback
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    const hasEmptyContent = detail.some((e) => e?.type === 'string_too_short' && Array.isArray(e.loc) && e.loc.includes('content'))
    if (hasEmptyContent) return 'A message was empty and could not be sent. Please write a message and try again.'
    const parts = detail.map((entry) => {
      if (!entry || typeof entry !== 'object') return String(entry)
      if (typeof entry.msg === 'string') {
        const loc = Array.isArray(entry.loc) ? entry.loc.slice(1).join('.') : ''
        return loc ? `${loc}: ${entry.msg}` : entry.msg
      }
      return JSON.stringify(entry)
    })
    const joined = parts.join('; ')
    return joined || fallback
  }
  if (typeof detail === 'object') {
    if (typeof detail.msg === 'string') return detail.msg
    try {
      return JSON.stringify(detail)
    } catch {
      return fallback
    }
  }
  return String(detail) || fallback
}

// Frontend concurrency limiter — prevents dashboard thundering herd
// e2-micro Nginx: 10r/s burst 60. Keeping JS concurrency bounded avoids burst spikes.
const MAX_CONCURRENT_REQUESTS = 6
let activeRequests = 0
const requestQueue = []

function withConcurrencyLimit(task) {
  return new Promise((resolve, reject) => {
    const run = async () => {
      activeRequests += 1
      try {
        const result = await task()
        resolve(result)
      } catch (error) {
        reject(error)
      } finally {
        activeRequests -= 1
        const next = requestQueue.shift()
        if (next) next()
      }
    }
    if (activeRequests < MAX_CONCURRENT_REQUESTS) run()
    else requestQueue.push(run)
  })
}

function isRetryableNetworkError(error) {
  const msg = error?.message ?? ''
  return (
    msg.includes('Failed to fetch') ||
    msg.includes('NetworkError') ||
    msg.includes('Load failed') ||
    msg.includes('too long')
  )
}

// Lightweight dedup + cache for GET on e2-micro single worker (reduces thundering herd)
// Default policy: cache GETs for 30s unless caller opts out with useCache:false or useCacheTtl:0
const pendingRequests = new Map()
const getCache = new Map() // key -> { expires, data }
let cacheRevision = 0
const DEFAULT_GET_CACHE_TTL_MS = 30_000
const GET_CACHE_MAX_SIZE = 150

// Per-path TTL overrides (ms) — longer for slowly changing prefs/statuses to reduce India<->US RTTs
const CACHE_TTL_OVERRIDES = [
  { match: (p) => p.includes('/auth/sessions'), ttl: 0 }, // always live
  { match: (p) => p.includes('/usage/'), ttl: 15_000 },
  { match: (p) => p.includes('/eve/sessions') || p.includes('/eve/memories'), ttl: 30_000 },
  {
    match: (p) =>
      p.includes('/ui/preferences') ||
      p.includes('/settings/ai-models') ||
      p.includes('/eve/skills') ||
      p.includes('/settings/competitive-coding') ||
      p.includes('/hackathon-sources') ||
      p.includes('/settings/eve-speech') ||
      p.includes('/eve/avatar/preferences') ||
      p.includes('/eve/avatar/models') ||
      p.includes('/settings/eve-memory'),
    ttl: 180_000,
  },
  {
    match: (p) =>
      p.includes('/auth/me') ||
      p.includes('/bootstrap') ||
      p.includes('/auth/combine-account/list') ||
      (p.includes('/integrations/') && (p.includes('/status') || p.includes('/accounts'))) ||
      p.includes('/whatsapp/settings') ||
      p.includes('/milestones') ||
      p.includes('/scheduler/preferences'),
    ttl: 120_000,
  },
  {
    match: (p) =>
      p.includes('/dashboard-overview') ||
      p.includes('/projects') ||
      p.includes('/jobs') ||
      p.includes('/hackathons') ||
      p.includes('/documents') ||
      p.includes('/payments') ||
      p.includes('/contests'),
    ttl: 60_000,
  },
]

function resolveCacheTtl(path, explicitTtl) {
  if (typeof explicitTtl === 'number') return explicitTtl
  for (const o of CACHE_TTL_OVERRIDES) if (o.match(path)) return o.ttl
  return DEFAULT_GET_CACHE_TTL_MS
}

function cacheKey(method, url) {
  return `${method}:${url}`
}

function shouldCacheGet(path, useCache, useCacheTtl, method) {
  if (method !== 'GET') return false
  if (useCache === false) return false
  if (typeof useCacheTtl === 'number' && useCacheTtl === 0) return false
  const ttl = resolveCacheTtl(path, useCacheTtl)
  return ttl > 0
}

function getTtlForPath(path, useCacheTtl) {
  return resolveCacheTtl(path, useCacheTtl)
}

export async function fetchWithTimeout(url, options = {}, timeoutMs = DEFAULT_REQUEST_TIMEOUT_MS) {
  const controller = new AbortController()
  const abort = () => controller.abort(options.signal.reason)
  if (options.signal?.aborted) abort()
  else options.signal?.addEventListener('abort', abort, { once: true })
  const timeoutId = window.setTimeout(() => controller.abort(), timeoutMs)

  try {
    return await fetch(url, {
      ...options,
      signal: controller.signal,
    })
  } catch (error) {
    if (error.name === 'AbortError' && !options.signal?.aborted) {
      throw requestError('The server took too long to respond. Please try again.', 'timeout')
    }
    throw error
  } finally {
    window.clearTimeout(timeoutId)
    options.signal?.removeEventListener('abort', abort)
  }
}

export async function apiRequest(
  path = '',
  {
    basePath = '',
    authRequired = true,
    errorMessage = 'The request could not be completed.',
    missingTokenMessage = 'Sign in to continue.',
    timeoutMs = DEFAULT_REQUEST_TIMEOUT_MS,
    notFoundMessage = null,
    onFetchError = null,
    retries = 0,
    useCache = undefined,
    useCacheTtl = undefined,
    persistCache = false,
    invalidate = [],
    ...fetchOptions
  } = {},
) {
  const method = (fetchOptions.method || 'GET').toUpperCase()
  // Default retries: idempotent GETs retry on 429/503/network; mutations do not
  if (retries === 0 && method === 'GET') retries = DEFAULT_RETRIES_FOR_IDEMPOTENT
  const fullPath = `${basePath}${path}`
  const fullUrl = `${API_URL}${fullPath}`
  const token = authRequired ? getStoredAuthToken() : null
  // The token is part of the key: after switching accounts, nobody may see the other one's answers
  const dedupKey = cacheKey(method, `${fullUrl}${JSON.stringify(fetchOptions.body || '')}|${token ?? ''}`)
  const effectiveUseCache = shouldCacheGet(fullPath, useCache, useCacheTtl, method)
  const revision = cacheRevision

  // GET cache for idempotent reads — reduces e2-micro load & spam
  if (effectiveUseCache && !fetchOptions.body) {
    const cached = getCache.get(dedupKey)
    if (cached && cached.expires > Date.now()) {
      return cached.data
    }
  }

  // Dedup concurrent identical GETs
  if (method === 'GET' && pendingRequests.has(dedupKey)) {
    return pendingRequests.get(dedupKey)
  }

  const headers = {}
  if (authRequired) {
    if (!token) throw requestError(missingTokenMessage, 'authentication')
    headers.Authorization = `Bearer ${token}`
  }
  // Multi-device: identify device for session creation & per-device metrics.
  // Skip custom headers on unauthenticated public GETs (e.g. /contests) to keep them CORS-simple (0 preflight).
  if (authRequired || method !== 'GET') {
    try {
      headers['X-Device-Id'] = getDeviceId()
      headers['X-Device-Name'] = getDeviceName()
    } catch {
      // ignore storage access errors (private mode)
    }
  }
  // The browser labels form data itself, with the boundary between its parts
  if (fetchOptions.body && !(fetchOptions.body instanceof FormData)) headers['Content-Type'] = 'application/json'

  const exec = async (attempt = 0) => {
    if (globalThis.navigator?.onLine === false) {
      throw requestError('You are offline. Reconnect and try again.', 'offline')
    }
    let response
    try {
      response = await withConcurrencyLimit(() =>
        fetchWithTimeout(fullUrl, {
          mode: 'cors',
          credentials: 'omit',
          ...fetchOptions,
          headers: { ...headers, ...fetchOptions.headers },
        }, timeoutMs)
      )
    } catch (error) {
      // Retry on timeout / network / CORS-blocked (Failed to fetch) for transient e2-micro burst throttling
      // Nginx 429 without CORS manifests as TypeError: Failed to fetch — retry with jitter
      if (attempt < retries && isRetryableNetworkError(error)) {
        const jitter = 100 + Math.random() * 200
        const delay = 350 * Math.pow(1.8, attempt) + jitter
        await new Promise((r) => setTimeout(r, delay))
        return exec(attempt + 1)
      }
      if (onFetchError) throw onFetchError(error)
      // Surface a friendlier message for CORS/network failures
      if (isRetryableNetworkError(error)) {
        throw requestError('Network error — please check your connection and try again.', error.category ?? 'network')
      }
      throw error
    }

    if (!response.ok) {
      // Retry on 429/502/503 with backoff + jitter (respects Retry-After when Nginx/RateLimit sends it)
      if (attempt < retries && [429, 502, 503].includes(response.status)) {
        const retryAfter = parseInt(response.headers.get('Retry-After') || '0', 10)
        const baseDelay = retryAfter ? retryAfter * 1000 : 400 * Math.pow(2, attempt)
        const jitter = 100 + Math.random() * 200
        const delay = baseDelay + jitter
        await new Promise((r) => setTimeout(r, delay))
        return exec(attempt + 1)
      }
      if (notFoundMessage && response.status === 404) {
        throw requestError(notFoundMessage, 'missing', { status: 404 })
      }
      let failure = null
      try {
        failure = await response.json()
      } catch {
        // response was not valid JSON (e.g. HTML error page)
      }
      // Multi-device: revoked/expired token → force sign out so other device sees 401
      // An answer that comes late, after signing in again, says nothing about the new session
      if (response.status === 401 && authRequired && getStoredAuthToken() === token) {
        try {
          clearAuthSession()
          window.dispatchEvent(new CustomEvent('stride:session-revoked'))
        } catch (error) {
          console.warn('Could not end the session here:', error)
        }
      }
      const detailMessage = formatErrorDetail(failure?.detail, errorMessage)
      throw requestError(detailMessage, categoryForStatus(response.status), {
        status: response.status,
        detail: failure?.detail,
      })
    }
    if (invalidate.length) invalidateRequestCache((key) => invalidate.some((fragment) => key.includes(fragment)))
    if (response.status === 204) return null
    try {
      const data = await response.json()
      if (effectiveUseCache && revision === cacheRevision) {
        const ttl = getTtlForPath(fullPath, useCacheTtl)
        getCache.set(dedupKey, { data, expires: Date.now() + ttl })
        // Bound cache size (LRU-ish: drop oldest)
        if (getCache.size > GET_CACHE_MAX_SIZE) {
          const firstKey = getCache.keys().next().value
          getCache.delete(firstKey)
        }
        if (persistCache) {
          writeSessionSnapshot(fullUrl, token, data)
        }
      }
      return data
    } catch {
      throw requestError('Received an invalid response from the server.', 'service')
    }
  }

  const promise = exec()
  if (method === 'GET') {
    pendingRequests.set(dedupKey, promise)
    const removePending = () => {
      if (pendingRequests.get(dedupKey) === promise) pendingRequests.delete(dedupKey)
    }
    void promise.then(removePending, removePending)
  }
  return promise
}

export function readCachedResponse(path = '', { basePath = '', authRequired = true, maxAgeMs } = {}) {
  const fullUrl = `${API_URL}${basePath}${path}`
  const token = authRequired ? getStoredAuthToken() : null
  if (authRequired && !token) return null
  const memKey = cacheKey('GET', `${fullUrl}""|${token ?? ''}`)
  const cached = getCache.get(memKey)
  if (cached && cached.expires > Date.now()) return cached.data
  return readSessionSnapshot(fullUrl, token, maxAgeMs)
}

export function clearRequestCache() {
  invalidateRequestCache(() => true)
}

export function invalidateRequestCache(predicate) {
  cacheRevision += 1
  for (const key of getCache.keys()) {
    if (predicate(key)) getCache.delete(key)
  }
  for (const key of pendingRequests.keys()) {
    if (predicate(key)) pendingRequests.delete(key)
  }
  clearSessionSnapshots(predicate)
}

export function invalidateCacheForPath(pathFragment) {
  invalidateRequestCache((key) => key.includes(pathFragment))
}
