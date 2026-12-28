export const routeTitles = {
  '/': 'Stride — AI Timetable & Task Scheduler',
  '/login': 'Log in — Stride',
  '/signup': 'Create account — Stride',
  '/forgot-password': 'Forgot password — Stride',
  '/onboarding': 'Set up your workspace — Stride',
  '/privacy': 'Privacy policy — Stride',
  '/terms': 'Terms of service — Stride',
  '/mcp/authorize': 'Authorize AI app — Stride',
}

export function detectNativeApp() {
  try {
    if (typeof window !== 'undefined') {
      if (window.Capacitor?.isNativePlatform?.() && window.Capacitor.isNativePlatform()) return true
      if (window.__TAURI__) return true
      if (navigator.userAgent.includes('Capacitor') || navigator.userAgent.includes('Tauri')) return true
      if (window.location.protocol === 'capacitor:' || window.location.protocol === 'tauri:') return true
    }
  } catch (error) {
    console.debug('Could not detect the native app:', error)
  }
  return false
}

/** The token of a password reset link: `#reset-token=…`, or the older `reset_token` and `?token=` forms. */
export function parseResetToken() {
  const hash = new URLSearchParams((window.location.hash || '').replace(/^#/, ''))
  const search = new URLSearchParams(window.location.search || '')
  for (const name of ['reset-token', 'reset_token']) {
    const token = (hash.get(name) || search.get(name))?.trim()
    if (token) return token
  }
  return search.get('token')?.trim() || null
}

export function buildUserProfile(activeUser) {
  if (!activeUser) return null
  const fullName =
    activeUser.displayName?.trim() ||
    activeUser.email?.split('@')[0] ||
    'Stride user'
  const nameParts = fullName.split(/\s+/).filter(Boolean)
  const isGoogle = Boolean(
    activeUser.providerData?.some(
      ({ providerId }) => providerId === 'google.com',
    ) || activeUser.google_auth
  )
  return {
    uid: activeUser.uid,
    fullName,
    firstName: nameParts[0],
    initials: nameParts.slice(0, 2).map((part) => part[0]).join('').toUpperCase(),
    email: activeUser.email ?? 'No email available',
    emailVerified: Boolean(activeUser.emailVerified || activeUser.email_verified || isGoogle),
    role: 'Member',
    roleLabel: isGoogle ? 'Google account' : 'Email account',
    photoURL: activeUser.photoURL || activeUser.photoUrl || activeUser.photo_url || activeUser.avatar_url || activeUser.picture || null,
  }
}

export function resolveLayoutPage(activePage) {
  if (activePage === 'project-detail') return 'projects'
  if (activePage === 'hackathon-detail') return 'hackathons'
  if (activePage === 'document-opener') return 'documents'
  if (activePage === 'eve-sessions' || activePage === 'eve-skills' || activePage === 'eve-memory' || activePage === 'eve-call' || activePage === 'eve-schedules') return 'eve'
  if (activePage === 'competitive-coding') return 'compete'
  return activePage
}
