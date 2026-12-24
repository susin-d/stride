import { API_URL, apiRequest } from './request'
import { clearAuthSession, getStoredAuthToken, getStoredUser, setStoredAuthToken } from './authStorage'

// Pure storage/device helpers live in ./authStorage so request.js can use
// them without importing this module (avoids a request <-> authApi cycle).
// Re-exported here so existing `from './authApi'` call sites keep working.
export {
  clearAuthSession,
  getDeviceId,
  getDeviceName,
  getStoredAuthToken,
  getStoredUser,
  setDeviceName,
  setStoredAuthToken,
} from './authStorage'

// Only a parameter that is called exactly `token` is a login. Links to reset a password, verify an
// address or combine accounts carry tokens too, as `#reset-token=…` or `#verify-email?token=…`.
function loginTokenIn(parameters) {
  return new URLSearchParams(parameters.replace(/^[#?]/, '')).get('token')?.trim() || null
}

export function consumeAuthTokenFromHash() {
  const token = loginTokenIn(window.location.hash || '')
  if (!token) return false

  setStoredAuthToken(token, undefined)
  window.history.replaceState({}, '', window.location.pathname)
  return true
}

function nativeOAuthDestination(url) {
  return new URL(url).searchParams.get('onboarding') === '1' ? '/onboarding' : '/app/dashboard'
}

/** For the deep links that open the Android and desktop apps. */
export function consumeAuthTokenFromUrl(url) {
  let target
  try {
    target = new URL(url)
  } catch {
    return false
  }
  const token = loginTokenIn(target.search) || loginTokenIn(target.hash)
  if (!token) return false

  setStoredAuthToken(token, undefined)
  // The Android app shows the login page in its own browser window
  import('@capacitor/browser').then(({ Browser }) => Browser.close()).catch(() => {})
  return true
}

let _nativeOAuthSetup = false
export function setupNativeOAuthListeners() {
  if (_nativeOAuthSetup || typeof window === 'undefined') return
  _nativeOAuthSetup = true
  // Capacitor Android deep-link
  try {
    const cap = window.Capacitor
    if (cap?.isNativePlatform?.()) {
      import('@capacitor/app').then(({ App }) => {
        App.addListener('appUrlOpen', (data) => {
          if (data?.url && data.url.includes('token=')) {
            if (consumeAuthTokenFromUrl(data.url)) {
              window.dispatchEvent(new Event('stride:auth-change'))
              window.location.replace(nativeOAuthDestination(data.url))
            }
          }
        }).catch(() => {})
      }).catch(() => {})
      // Also handle launch URL (cold start)
      try {
        import('@capacitor/app').then(({ App }) => {
          App.getLaunchUrl?.().then((res) => {
            if (res?.url?.includes('token=') && consumeAuthTokenFromUrl(res.url)) {
              const destination = nativeOAuthDestination(res.url)
              if (window.location.pathname !== destination) window.location.replace(destination)
            }
          }).catch(() => {})
        }).catch(() => {})
      } catch (error) {
        console.debug('Could not read the link that opened the app:', error)
      }
    }
  } catch (error) {
    console.warn('Could not listen for app links:', error)
  }
  // Tauri deep-link
  try {
    if (window.__TAURI__ || navigator.userAgent.includes('Tauri')) {
      import('@tauri-apps/plugin-deep-link').then(({ onOpenUrl }) => {
        onOpenUrl((urls) => {
          const list = Array.isArray(urls) ? urls : [urls]
          for (const u of list) {
            if (typeof u === 'string' && u.includes('token=')) {
              if (consumeAuthTokenFromUrl(u)) {
                window.location.replace(nativeOAuthDestination(u))
              }
            }
          }
        })
      }).catch(() => {})
      // Fallback: also check current URL for token (tauri://localhost?token=...)
      if (window.location.href.includes('token=')) consumeAuthTokenFromUrl(window.location.href)
    }
  } catch (error) {
    console.warn('Could not listen for desktop links:', error)
  }
  // Also check current location on web for native scheme passthrough (e.g. after redirect)
  try {
    if (window.location.href.includes('token=')) {
      // For web reuse of consume
      consumeAuthTokenFromHash()
    }
  } catch (error) {
    console.warn('Could not read a sign-in from the address:', error)
  }

  // Popup postMessage listener for web OAuth popup flows
  try {
    const apiOrigin = new URL(API_URL, window.location.href).origin
    window.addEventListener('message', (event) => {
      // Any page can send messages: from elsewhere this could log the user in to somebody else's account
      if (event.origin !== apiOrigin && event.origin !== window.location.origin) return
      if (event.data?.type === 'STRIDE_AUTH_SUCCESS' && event.data.data?.token) {
        setStoredAuthToken(event.data.data.token, event.data.data.user)
        window.dispatchEvent(new Event('stride:auth-change'))
      }
    })
  } catch (error) {
    console.warn('Could not listen for the sign-in window:', error)
  }
}

function request(path, options = {}) {
  return apiRequest(path, {
    errorMessage: 'Authentication request failed.',
    missingTokenMessage: 'Sign in to continue.',
    onFetchError: (error) =>
      new Error(
        error.message?.includes('Failed to fetch')
          ? 'Could not reach the Stride API. Start the backend server or set VITE_API_URL to a reachable API URL.'
          : error.message || 'Could not reach the Stride API.',
      ),
    ...options,
  })
}

/** Emails a code and returns the token to confirm it with. There is no account before that. */
export async function startSignup(email, password) {
  const result = await request('/auth/signup', {
    method: 'POST',
    body: JSON.stringify({ email, password }),
    authRequired: false,
  })
  return result.signup_token
}

export async function verifySignup(token, code) {
  const result = await request('/auth/signup/verify', {
    method: 'POST',
    body: JSON.stringify({ token, code }),
    authRequired: false,
  })
  setStoredAuthToken(result.token, result.user)
  return result.user
}

export async function loginWithEmail(email, password) {
  const result = await request('/auth/login', {
    method: 'POST',
    body: JSON.stringify({ email, password }),
    authRequired: false,
  })
  setStoredAuthToken(result.token, result.user)
  return result.user
}

export function requestPasswordReset(email) {
  return request('/auth/forgot-password', {
    method: 'POST',
    body: JSON.stringify({ email }),
    authRequired: false,
  })
}

export function verifyResetCode(email, code, token = '') {
  return request('/auth/verify-reset-code', {
    method: 'POST',
    body: JSON.stringify({ email, code, token }),
    authRequired: false,
  })
}

export function resetPassword(token, password) {
  return request('/auth/reset-password', {
    method: 'POST',
    body: JSON.stringify({ token, password }),
    authRequired: false,
  })
}

/** Signs out at once. The server ends the session too, so that a copied token stops working. */
export function logout() {
  if (getStoredAuthToken()) {
    request('/auth/logout', { method: 'POST' }).catch((error) => {
      console.warn('The server could not end this session:', error)
    })
  }
  clearAuthSession()
}

export function deleteAccount() {
  return request('/auth/account', { method: 'DELETE' })
}

export async function fetchCurrentUser() {
  const token = getStoredAuthToken()
  if (!token) return null
  try {
    const user = await request('/auth/me')
    setStoredAuthToken(token, user)
    return user
  } catch (error) {
    if (error.status === 401 || error.message?.includes('Sign in') || error.message?.includes('Invalid')) {
      clearAuthSession()
      return null
    }
    return getStoredUser()
  }
}

export async function updateUserProfile(displayName) {
  const updatedUser = await request('/auth/profile', {
    method: 'PATCH',
    body: JSON.stringify({ displayName }),
  })
  const current = getStoredUser() || {}
  const newUser = { ...current, displayName: updatedUser?.displayName || displayName }
  setStoredAuthToken(getStoredAuthToken(), newUser)
  return newUser
}

export async function beginGoogleOAuth() {
  const isCapacitorNative = (() => {
    try { return !!window.Capacitor?.isNativePlatform?.() && window.Capacitor.isNativePlatform() } catch { return false }
  })()
  const isTauri = typeof window !== 'undefined' && (!!window.__TAURI__ || navigator.userAgent.includes('Tauri'))
  let platform = 'web'
  let origin = typeof window !== 'undefined' ? window.location.origin : ''
  if (isCapacitorNative) {
    platform = 'android'
    // Use capacitor scheme as origin for backend validation
    origin = 'capacitor://localhost'
    // Also ensure listener is set up before opening browser
    setupNativeOAuthListeners()
  } else if (isTauri) {
    platform = 'tauri'
    origin = 'tauri://localhost'
    setupNativeOAuthListeners()
  }
  const data = await request(`/auth/google/login?origin=${encodeURIComponent(origin)}&platform=${platform}`, { authRequired: false })
  if (!data?.url) throw new Error('Could not initiate Google authentication.')

  if (platform === 'android') {
    try {
      const { Browser } = await import('@capacitor/browser')
      await Browser.open({ url: data.url, windowName: '_blank' })
      // Keep promise pending; deep-link will resolve via appUrlOpen
      return new Promise(() => {})
    } catch {
      // Fallback to system open via window
      window.location.assign(data.url)
      return new Promise(() => {})
    }
  }
  if (platform === 'tauri') {
    try {
      const shell = await import('@tauri-apps/plugin-shell').catch(() => null)
      if (shell?.open) {
        await shell.open(data.url)
      } else if (window.__TAURI__?.shell?.open) {
        await window.__TAURI__.shell.open(data.url)
      } else {
        window.open(data.url, '_blank', 'noopener')
      }
      return new Promise(() => {})
    } catch {
      window.location.assign(data.url)
      return new Promise(() => {})
    }
  }
  window.location.assign(data.url)
  return new Promise(() => {})
}

export function requestAccountCombine(targetEmail) {
  return request('/auth/combine-account/request', {
    method: 'POST',
    body: JSON.stringify({ target_email: targetEmail }),
  })
}

export function verifyAccountCombine(token) {
  return request('/auth/combine-account/verify', {
    method: 'POST',
    body: JSON.stringify({ token }),
    authRequired: false,
  })
}

export function fetchCombinedAccounts() {
  return request('/auth/combine-account/list')
}

export function unlinkCombinedAccount(targetIdentifier) {
  return request(`/auth/combine-account/unlink?target_identifier=${encodeURIComponent(targetIdentifier)}`, {
    method: 'DELETE',
  })
}

export function fetchDeviceSessions() {
  return request('/auth/sessions', { useCache: false })
}

export function renameDeviceSession(sessionId, deviceName) {
  return request(`/auth/sessions/${encodeURIComponent(sessionId)}`, {
    method: 'PATCH',
    body: JSON.stringify({ device_name: deviceName }),
  })
}

export function revokeDeviceSession(sessionId) {
  return request(`/auth/sessions/${encodeURIComponent(sessionId)}`, { method: 'DELETE' })
}

export function revokeOtherSessions() {
  return request('/auth/sessions/revoke-others', { method: 'POST' })
}

// Auto-setup native OAuth listeners on load (deep-link)
if (typeof window !== 'undefined') {
  try {
    // Defer to next tick so Capacitor bridge is ready
    setTimeout(() => { try { setupNativeOAuthListeners() } catch (error) { console.warn('Could not set up app sign-in:', error) } }, 0)
  } catch (error) {
    console.warn('Could not plan app sign-in:', error)
  }
}
