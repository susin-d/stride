import { AUTH_TOKEN_KEY as TOKEN_KEY, AUTH_USER_KEY as USER_KEY, DEVICE_ID_KEY, DEVICE_NAME_KEY } from './storageKeys'
import { clearSessionSnapshots } from './sessionCache'
// Pure auth/device storage helpers — zero imports.
//
// Lives apart from `authApi.js` on purpose: `request.js` needs these on every
// call (Authorization header + device headers + 401 cleanup), while
// `authApi.js` needs `apiRequest` from `request.js`. Keeping storage here
// breaks that cycle so `request.js` never imports `authApi.js`
// (previously a static import plus an ineffective dynamic import of the same
// module). `authApi.js` re-exports everything below for backward
// compatibility, so existing `from './authApi'` call sites keep working.


export function getDeviceId() {
  let id = localStorage.getItem(DEVICE_ID_KEY)
  if (!id) {
    id = (typeof crypto !== 'undefined' && crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random().toString(36).slice(2, 9)}`)
    localStorage.setItem(DEVICE_ID_KEY, id)
  }
  return id
}

export function getDeviceName() {
  const stored = localStorage.getItem(DEVICE_NAME_KEY)
  if (stored) return stored
  try {
    const ua = navigator.userAgent || ''
    if (/Mobile|Android|iPhone|iPad/.test(ua)) {
      if (/Android/.test(ua)) return 'Android device'
      if (/iPhone|iPad/.test(ua)) return 'iPhone'
      return 'Mobile device'
    }
    if (/Mac/.test(ua)) return 'Mac'
    if (/Windows/.test(ua)) return 'Windows PC'
    return 'Web browser'
  } catch {
    return 'Web browser'
  }
}

export function setDeviceName(name) {
  if (name) localStorage.setItem(DEVICE_NAME_KEY, String(name).slice(0, 255))
}

export function getStoredAuthToken() {
  return localStorage.getItem(TOKEN_KEY)
}

/** For this tab, and for the other open ones. */
function announceAuthChange() {
  window.dispatchEvent(new Event('stride:auth-change'))
  if (typeof BroadcastChannel === 'undefined') return
  const channel = new BroadcastChannel('stride-auth')
  channel.postMessage({ type: 'auth-change' })
  channel.close()
}

export function setStoredAuthToken(token, user = null) {
  const previousToken = localStorage.getItem(TOKEN_KEY)
  if (token) {
    localStorage.setItem(TOKEN_KEY, token)
  } else {
    localStorage.removeItem(TOKEN_KEY)
  }
  if (previousToken !== (token || null)) {
    clearSessionSnapshots()
  }
  if (user) {
    localStorage.setItem(USER_KEY, JSON.stringify(user))
  } else if (user === null) {
    localStorage.removeItem(USER_KEY)
  }
  announceAuthChange()
}

export function getStoredUser() {
  try {
    const data = localStorage.getItem(USER_KEY)
    return data ? JSON.parse(data) : null
  } catch {
    return null
  }
}

export function clearAuthSession() {
  localStorage.removeItem(TOKEN_KEY)
  localStorage.removeItem(USER_KEY)
  clearSessionSnapshots()
  announceAuthChange()
}
