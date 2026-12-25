import { useEffect, useLayoutEffect } from 'react'
import { resolveSection } from '../config/navigation'
import { confirmEmailVerification } from '../lib/emailApi'
import { verifyAccountCombine } from '../lib/authApi'
import { invalidateRequestCache } from '../lib/request'
import { CUSTOM_THEME_KEY } from '../lib/storageKeys'
import { applyTheme, readStoredMode } from '../themes/themeApplicator'
import { routeTitles } from './appUtils'

export function useAppTitle({ activePage, route, previousRouteRef }) {
  useEffect(() => {
    const pageName = activePage
      .split('-')
      .map((part) => part[0]?.toUpperCase() + part.slice(1))
      .join(' ')
    document.title = routeTitles[route] ?? `${pageName} — Stride`

    if (previousRouteRef.current !== route) {
      window.requestAnimationFrame(() => {
        const main = document.getElementById('main-content')
        main?.focus({ preventScroll: true })
      })
      previousRouteRef.current = route
    }
  }, [activePage, route, previousRouteRef])
}

/** Gives the open page the colour of its sidebar section (styles/themes/sections.css). */
export function useSectionColor(activePage, isAppRoute) {
  useLayoutEffect(() => {
    const section = isAppRoute ? resolveSection(activePage) : undefined
    if (!section) return undefined
    document.documentElement.dataset.section = section
    return () => delete document.documentElement.dataset.section
  }, [activePage, isAppRoute])
}

export function useAccountDeepLinks({ setSessionUser, setWorkspaceRefreshKey }) {
  useEffect(() => {
    const hash = window.location.hash || ''
    if (hash.includes('#combine-account?token=')) {
      const token = decodeURIComponent(hash.split('#combine-account?token=')[1] || '').trim()
      if (token) {
        verifyAccountCombine(token)
          .then((res) => {
            alert(res.message || 'Account verification successful! Accounts combined.')
            window.history.replaceState({}, '', window.location.pathname + window.location.search)
            setWorkspaceRefreshKey((prev) => prev + 1)
          })
          .catch((err) => {
            alert(err.message || 'Account combination link invalid or expired.')
            window.history.replaceState({}, '', window.location.pathname + window.location.search)
          })
      }
    } else if (hash.includes('#verify-email?token=')) {
      const token = decodeURIComponent(hash.split('#verify-email?token=')[1] || '').trim()
      if (token) {
        confirmEmailVerification(token)
          .then((res) => {
            alert(res.message || 'Email address verified successfully!')
            window.history.replaceState({}, '', window.location.pathname + window.location.search)
            setSessionUser((current) => (current ? { ...current, emailVerified: true } : null))
            setWorkspaceRefreshKey((prev) => prev + 1)
          })
          .catch((err) => {
            alert(err.message || 'Verification link invalid or expired.')
            window.history.replaceState({}, '', window.location.pathname + window.location.search)
          })
      }
    }
  }, [setSessionUser, setWorkspaceRefreshKey])
}

export function useAppTheme() {
  // Boot-time paint: the stored appearance is applied before any page mounts so
  // the first frame already matches the user's white/dark choice (ADR 0057).
  useEffect(() => {
    let saved = null
    try {
      saved = JSON.parse(localStorage.getItem(CUSTOM_THEME_KEY) || 'null')
    } catch (err) {
      console.error('Could not load stored appearance:', err)
    }
    applyTheme(saved && typeof saved === 'object' ? saved : { mode: readStoredMode() })
  }, [])
}

export function useAuthRedirects({ authReady, activeUser, resetToken, route, setRoute, setActivePage, setSelectedProjectId }) {
  useEffect(() => {
    if (
      authReady &&
      activeUser &&
      !resetToken &&
      (route === '/' || route === '/login' || route === '/signup' || route === '/forgot-password' || route === '/auth')
    ) {
      window.history.replaceState({}, '', '/scheduler')
      setRoute('/scheduler')
      setActivePage('scheduler')
      setSelectedProjectId(null)
    }
  }, [authReady, activeUser, route, setRoute, setActivePage, setSelectedProjectId, resetToken])

  useEffect(() => {
    if (route === '/app' || route === '/app/') {
      const next = `/scheduler${window.location.search}${window.location.hash}`
      window.history.replaceState({}, '', next)
      setRoute('/scheduler')
      setActivePage('scheduler')
      return
    }
    if (route.startsWith('/app/')) {
      const stripped = route.slice(4) || '/scheduler'
      const next = `${stripped}${window.location.search}${window.location.hash}`
      window.history.replaceState({}, '', next)
      setRoute(stripped)
      return
    }
    if (route === '/competitive') {
      window.history.replaceState({}, '', '/competitive-coding')
      setRoute('/competitive-coding')
      setActivePage('competitive-coding')
    }
  }, [route, setRoute, setActivePage])
}

export function useSessionEvents({ setSessionUser, setWorkspaceRefreshKey, clearAuthSession }) {
  useEffect(() => {
    const onRevoked = () => {
      clearAuthSession()
      setSessionUser(null)
      window.history.pushState({}, '', '/login')
      window.dispatchEvent(new PopStateEvent('popstate'))
    }
    window.addEventListener('stride:session-revoked', onRevoked)
    const onSync = () => setWorkspaceRefreshKey((k) => k + 1)
    const onReconnect = () => {
      invalidateRequestCache(() => true)
      onSync()
    }
    window.addEventListener('stride:sync-invalidate', onSync)
    window.addEventListener('online', onReconnect)
    return () => {
      window.removeEventListener('stride:session-revoked', onRevoked)
      window.removeEventListener('stride:sync-invalidate', onSync)
      window.removeEventListener('online', onReconnect)
    }
  }, [setSessionUser, setWorkspaceRefreshKey, clearAuthSession])
}
