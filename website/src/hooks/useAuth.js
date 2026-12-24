import { useEffect, useState } from 'react'
import { clearRequestCache } from '../lib/request'
import { consumeAuthTokenFromHash, fetchCurrentUser, getStoredUser } from '../lib/authApi'
import { AUTH_TOKEN_KEY, AUTH_USER_KEY } from '../lib/storageKeys'

export function useAuth() {
  const [currentUser, setCurrentUser] = useState(() => getStoredUser())
  const [authReady, setAuthReady] = useState(false)

  useEffect(() => {
    let mounted = true

    async function checkAuth() {
      consumeAuthTokenFromHash()
      const user = await fetchCurrentUser()
      if (mounted) {
        setCurrentUser(user)
        setAuthReady(true)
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
