import { SESSION_CACHE_PREFIX } from './storageKeys'

const MAX_SESSION_ENTRIES = 40
const DEFAULT_MAX_AGE_MS = 10 * 60_000

function tokenFingerprint(token) {
  if (!token) return 'anon'
  let hash = 2166136261
  for (let i = 0; i < token.length; i += 1) {
    hash ^= token.charCodeAt(i)
    hash = Math.imul(hash, 16777619)
  }
  return (hash >>> 0).toString(36)
}

function storageKey(url, token) {
  return `${SESSION_CACHE_PREFIX}${tokenFingerprint(token)}:${url}`
}

export function readSessionSnapshot(url, token, maxAgeMs = DEFAULT_MAX_AGE_MS) {
  if (typeof sessionStorage === 'undefined') return null
  try {
    const raw = sessionStorage.getItem(storageKey(url, token))
    if (!raw) return null
    const parsed = JSON.parse(raw)
    if (!parsed || typeof parsed.savedAt !== 'number') return null
    if (Date.now() - parsed.savedAt > maxAgeMs) {
      sessionStorage.removeItem(storageKey(url, token))
      return null
    }
    return parsed.data
  } catch {
    return null
  }
}

export function writeSessionSnapshot(url, token, data) {
  if (typeof sessionStorage === 'undefined') return
  const key = storageKey(url, token)
  try {
    const keys = []
    for (let i = 0; i < sessionStorage.length; i += 1) {
      const k = sessionStorage.key(i)
      if (k && k.startsWith(SESSION_CACHE_PREFIX)) keys.push(k)
    }
    if (keys.length >= MAX_SESSION_ENTRIES) {
      for (const oldKey of keys.slice(0, keys.length - MAX_SESSION_ENTRIES + 1)) {
        sessionStorage.removeItem(oldKey)
      }
    }
    sessionStorage.setItem(key, JSON.stringify({ savedAt: Date.now(), data }))
  } catch {
    // Ignore quota or private-mode errors
  }
}

export function clearSessionSnapshots(predicate = null) {
  if (typeof sessionStorage === 'undefined') return
  try {
    const toRemove = []
    for (let i = 0; i < sessionStorage.length; i += 1) {
      const key = sessionStorage.key(i)
      if (!key || !key.startsWith(SESSION_CACHE_PREFIX)) continue
      if (!predicate || predicate(key)) toRemove.push(key)
    }
    for (const key of toRemove) sessionStorage.removeItem(key)
  } catch {
    // Ignore storage access errors
  }
}
