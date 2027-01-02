import { useCallback, useEffect, useMemo, useState } from 'react'

const workspacePages = new Set([
  'scheduler',
  'sources',
  'dashboard',
  'inbox',
  'opportunities',
  'eve',
  'eve-chat',
  'eve-sessions',
  'eve-skills',
  'eve-memory',
  'eve-call',
  'eve-schedules',
  'stats',
  'todo',
  'payments',
  'watchlist',
  'calendar',
  'mails',
  'whatsapp',
  'chats',
  'calls',
  'contacts',
  'competitive-coding',
  'compete',
  'hackathons',
  'projects',
  'jobs',
  'documents',
  'workspace',
  'profile',
  'themes',
  'setting',
  'trash',
  'usage',
])

const PUBLIC_ROUTES = new Set([
  '/',
  '/login',
  '/signup',
  '/forgot-password',
  '/onboarding',
  '/privacy',
  '/terms',
  '/auth',
  '/mcp/authorize',
])

function stripAppPrefix(pathname) {
  if (pathname === '/app' || pathname === '/app/') return '/scheduler'
  if (pathname.startsWith('/app/')) return pathname.slice(4)
  return pathname
}

export function isWorkspaceRoute(pathname) {
  const normalized = stripAppPrefix(pathname)
  return !PUBLIC_ROUTES.has(normalized) && normalized !== '/avatar-overlay'
}

/** Id of the open Eve chat, from /eve/chat/<id>. */
export function eveChatIdFromPath(pathname) {
  const [, page, section, chatId] = stripAppPrefix(pathname).split('/')
  return page === 'eve' && section === 'chat' && chatId ? decodeURIComponent(chatId) : null
}

function workspaceStateFromPath(pathname) {
  const normalized = stripAppPrefix(pathname)
  if (!isWorkspaceRoute(normalized)) {
    return { page: 'scheduler', projectId: null, documentId: null, hackathonId: null, watchlistId: null }
  }
  const [, page, detailId, subId] = normalized.split('/')
  if (page === 'custom' && detailId) {
    return { page: `custom-${detailId}`, projectId: null, documentId: null, hackathonId: null, watchlistId: null }
  }
  if (page === 'competitive') {
    return { page: 'competitive-coding', projectId: null, documentId: null, hackathonId: null, watchlistId: null }
  }
  if (page === 'projects' && detailId) {
    return { page: 'project-detail', projectId: detailId, documentId: null, hackathonId: null, watchlistId: null }
  }
  if (page === 'documents' && detailId) {
    return { page: 'document-opener', projectId: null, documentId: detailId, hackathonId: null, watchlistId: null }
  }
  if (page === 'hackathons' && detailId) {
    return { page: 'hackathon-detail', projectId: null, documentId: null, hackathonId: detailId, watchlistId: null }
  }
  if (page === 'watchlist' && (detailId === 'person' || detailId === 'network') && subId) {
    return { page: 'watchlist-entity', projectId: null, documentId: null, hackathonId: null, watchlistId: `${detailId}:${decodeURIComponent(subId)}` }
  }
  if (page === 'watchlist' && detailId) {
    return { page: 'watchlist-detail', projectId: null, documentId: null, hackathonId: null, watchlistId: decodeURIComponent(detailId) }
  }
  if (page === 'eve' && detailId) {
    const validEveSubpages = {
      chat: 'eve',
      sessions: 'eve-sessions',
      skills: 'eve-skills',
      memory: 'eve-memory',
      call: 'eve-call',
      schedules: 'eve-schedules',
    }
    return { page: validEveSubpages[detailId] || 'eve', projectId: null, documentId: null, hackathonId: null, watchlistId: null }
  }
  return {
    page: workspacePages.has(page) ? page : 'scheduler',
    projectId: null,
    documentId: null,
    hackathonId: null,
    watchlistId: null,
  }
}

export function useRouter() {
  const [route, setRoute] = useState(() => window.location.pathname)
  const initialWorkspace = useMemo(
    () => workspaceStateFromPath(window.location.pathname),
    [],
  )
  const [activePage, setActivePage] = useState(initialWorkspace.page)
  const [selectedProjectId, setSelectedProjectId] = useState(
    initialWorkspace.projectId,
  )
  const [selectedDocumentId, setSelectedDocumentId] = useState(
    initialWorkspace.documentId,
  )
  const [selectedHackathonId, setSelectedHackathonId] = useState(
    initialWorkspace.hackathonId,
  )
  const [selectedWatchlistId, setSelectedWatchlistId] = useState(
    initialWorkspace.watchlistId,
  )

  useEffect(() => {
    const syncRoute = () => {
      const pathname = window.location.pathname
      const workspace = workspaceStateFromPath(pathname)
      setRoute(pathname)
      if (isWorkspaceRoute(pathname)) {
        setActivePage(workspace.page)
        setSelectedProjectId(workspace.projectId)
        setSelectedDocumentId(workspace.documentId)
        setSelectedHackathonId(workspace.hackathonId)
        setSelectedWatchlistId(workspace.watchlistId)
      }
    }

    window.addEventListener('popstate', syncRoute)
    return () => window.removeEventListener('popstate', syncRoute)
  }, [])

  const navigate = useCallback((page, options = {}) => {
    let path = '/scheduler'

    if (page.startsWith('custom-')) {
      const slug = page.slice(7)
      path = `/custom/${slug}`
    } else if (page === 'landing') path = '/'
    else if (page === 'auth') path = '/login'
    else if (page === 'privacy') path = '/privacy'
    else if (page === 'terms') path = '/terms'
    else if (page === 'onboarding') path = '/onboarding'
    else if (page === 'project-detail' && options.projectId) {
      path = `/projects/${options.projectId}`
    } else if (page === 'document-opener' && options.documentId) {
      path = `/documents/${options.documentId}`
    } else if (page === 'hackathon-detail' && options.hackathonId) {
      path = `/hackathons/${options.hackathonId}`
    } else if (page === 'watchlist-detail' && options.watchlistId) {
      path = `/watchlist/${encodeURIComponent(options.watchlistId)}`
    } else if (page === 'watchlist-entity' && options.entityType && options.entityId) {
      path = `/watchlist/${encodeURIComponent(options.entityType)}/${encodeURIComponent(options.entityId)}`
    } else if (page === 'competitive-coding') {
      path = '/competitive-coding'
    } else if (page === 'eve-sessions') {
      path = '/eve/sessions'
    } else if (page === 'eve-skills') {
      path = '/eve/skills'
    } else if (page === 'eve-memory') {
      path = '/eve/memory'
    } else if (page === 'eve-call') {
      path = '/eve/call'
    } else if (page === 'eve-schedules') {
      path = '/eve/schedules'
    } else if (page === 'eve' || page === 'eve-chat') {
      path = options.eveChatId ? `/eve/chat/${encodeURIComponent(options.eveChatId)}` : '/eve'
    } else if (workspacePages.has(page)) {
      path = `/${page}`
    }

    window.history[options.replace ? 'replaceState' : 'pushState']({}, '', path)
    setRoute(path)

    if (isWorkspaceRoute(path)) {
      setActivePage(page)
      setSelectedProjectId(options.projectId ?? null)
      setSelectedDocumentId(options.documentId ?? null)
      setSelectedHackathonId(options.hackathonId ?? null)
      setSelectedWatchlistId(
        options.watchlistId
          ?? (options.entityType && options.entityId ? `${options.entityType}:${options.entityId}` : null),
      )
    }
  }, [])

  return {
    route,
    setRoute,
    activePage,
    setActivePage,
    selectedProjectId,
    setSelectedProjectId,
    selectedDocumentId,
    setSelectedDocumentId,
    selectedHackathonId,
    setSelectedHackathonId,
    selectedWatchlistId,
    setSelectedWatchlistId,
    navigate,
  }
}
