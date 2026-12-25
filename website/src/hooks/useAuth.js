import { useEffect, useState } from 'react'
import { clearRequestCache } from '../lib/request'
import { consumeAuthTokenFromHash, fetchCurrentUser, getStoredAuthToken, getStoredUser, setStoredAuthToken } from '../lib/authApi'
import { fetchBootstrap } from '../lib/bootstrapApi'
import { AUTH_TOKEN_KEY, AUTH_USER_KEY } from '../lib/storageKeys'

function initialAuthState() {
  consumeAuthTokenFromHash()
  const token = getStoredAuthToken()
  const user = token ? getStoredUser() : null
  // Optimistic auth: returning users with a stored token + user render immediately
  // without blocking behind WaveLoader for an India<->US round trip. Any 401 from
  // background /bootstrap validation immediately revokes the session.
  return { user, ready: Boolean(token && user) }
}

export function useAuth() {
  const [initial] = useState(initialAuthState)
  const [currentUser, setCurrentUser] = useState(initial.user)
  const [authReady, setAuthReady] = useState(initial.ready)

  useEffect(() => {
    let mounted = true

    async function checkAuth() {
      consumeAuthTokenFromHash()
      const token = getStoredAuthToken()
      if (!token) {
        if (mounted) {
          setCurrentUser(null)
          setAuthReady(true)
        }
        return
      }
      try {
        const data = await fetchBootstrap()
        const user = data?.user ?? (await fetchCurrentUser())
        if (user) setStoredAuthToken(token, user)
        if (mounted) {
          setCurrentUser(user)
          setAuthReady(true)
        }
      } catch (error) {
        if (error?.status === 404) {
          const user = await fetchCurrentUser()
          if (mounted) {
            setCurrentUser(user)
            setAuthReady(true)
          }
          return
        }
        if (mounted) {
          if (error?.status === 401) setCurrentUser(null)
          else setCurrentUser(getStoredUser())
          setAuthReady(true)
        }
      }
    }

    checkAuth()

    const handleAuthChange = () => {
      if (mounted) {
        setCurrentUser(getStoredUser())
      }
    }

    const handleStorage = (e) => {
      if (!e.key || e.key === AUTH_TOKEN_KEY || e.key === AUTH_USER_KEY) {
        if (mounted) setCurrentUser(getStoredUser())
      }
      if (e.key && e.key.startsWith('stride:')) {
        clearRequestCache()
      }
    }

    window.addEventListener('stride:auth-change', handleAuthChange)
    window.addEventListener('storage', handleStorage)
    const bc = (() => {
      try {
        if (typeof BroadcastChannel === 'undefined') return null
        const ch = new BroadcastChannel('stride-auth')
        ch.onmessage = (msg) => {
          if (msg?.data?.type === 'auth-change' && mounted) setCurrentUser(getStoredUser())
        }
        return ch
      } catch { return null }
    })()
    return () => {
      mounted = false
      window.removeEventListener('stride:auth-change', handleAuthChange)
      window.removeEventListener('storage', handleStorage)
      try { bc?.close() } catch (error) { console.debug('Could not close the sign-in channel:', error) }
    }
  }, [])

  return { currentUser, authReady }
}
