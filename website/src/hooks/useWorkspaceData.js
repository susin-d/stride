import { useCallback, useEffect, useRef, useState } from 'react'
import { loadDocuments, mapDocumentFromApi } from '../lib/documentsApi'
import { loadPlatformCodingStats } from '../lib/codingStatsApi'
import { loadGithubData } from '../lib/githubApi'
import { loadTodos, mapTodoFromApi } from '../lib/todosApi'
import { loadPayments, mapPaymentFromApi } from '../lib/paymentsApi'
import { loadGoogleCalendarData } from '../lib/googleCalendar'
import { fetchBootstrap } from '../lib/bootstrapApi'
import { readCachedResponse } from '../lib/request'
import { whatsappSocket } from '../lib/whatsappSocket'
import { useCalendarData } from './useCalendarData'
import { autoPromptNotificationPermission } from '../utils/browserNotifications'
import {
  loadContests,
  loadDashboardOverview,
  loadHackathons,
  loadJobs,
  loadNotifications,
  loadProjects,
  mapHackathon,
  mapJob,
  mapProject,
} from '../lib/workspaceApi'
import { ENABLED_PLATFORMS_KEY } from '../lib/storageKeys'
import { invalidateWorkspaceCache } from '../lib/workspaceCache'
import { NO_OVERFLOW, overviewOverflow } from '../dashboard/overflow'

// Resources each page actually renders. Pages absent from this map (scheduler, eve,
// workspace, mails, whatsapp, calls, settings, etc.) trigger ZERO workspace fetches.
const PAGE_RESOURCE_NEEDS = {
  dashboard: ['overview', 'calendar'],
  calendar: ['overview', 'calendar'],
  todo: ['todos-all'],
  projects: ['projects'],
  'project-detail': ['projects'],
  jobs: ['jobs', 'documents'],
  opportunities: ['jobs', 'documents'],
  documents: ['documents'],
  'document-opener': ['documents'],
  hackathons: ['hackathons'],
  'hackathon-detail': ['hackathons'],
  compete: ['contests'],
  'competitive-coding': ['contests'],
  stats: ['projects', 'hackathons', 'contests'],
}

const GITHUB_FULL_PAGES = new Set(['projects', 'project-detail', 'stats'])

function useDebouncedValue(value, delayMs) {
  const [debounced, setDebounced] = useState(value)
  useEffect(() => {
    const id = window.setTimeout(() => setDebounced(value), delayMs)
    return () => window.clearTimeout(id)
  }, [value, delayMs])
  return debounced
}

function readEnabledPlatforms() {
  try {
    return JSON.parse(localStorage.getItem(ENABLED_PLATFORMS_KEY) ?? '["codeforces","codechef","leetcode"]')
  } catch {
    return ['codeforces', 'codechef', 'leetcode']
  }
}

function groupContestItems(rawItems) {
  const enabledPlatforms = readEnabledPlatforms()
  const sites = (rawItems ?? []).reduce((acc, contest) => {
    const id = contest.platformId || 'contests'
    const site = acc.find((item) => item.id === id)
    if (site) site.contests.push(contest)
    else acc.push({ id, name: id, shortName: id.slice(0, 2).toUpperCase(), description: 'Upcoming contests.', contests: [contest] })
    return acc
  }, [])
  return sites.filter((site) => enabledPlatforms.includes(site.id))
}

export function useWorkspaceData(currentUser, activePage, refreshKey = 0) {
  const currentUserId = currentUser?.uid ?? null
  const debouncedRefreshKey = useDebouncedValue(refreshKey, 250)
  const [projects, setProjects] = useState([])
  const [jobs, setJobs] = useState([])
  const [documents, setDocuments] = useState([])
  const [codingStats, setCodingStats] = useState(() => ({
    codeforces: {},
    codechef: {},
    leetcode: {},
    github: {},
  }))
  const [tasks, setTasks] = useState([])
  const [notifications, setNotifications] = useState([])
  const [contestSites, setContestSites] = useState([])
  const [hackathons, setHackathons] = useState([])
  const [payments, setPayments] = useState([])
  const [pagination, setPagination] = useState({ jobs: {}, projects: {}, hackathons: {}, notifications: {}, contests: {} })
  const [loadingMore, setLoadingMore] = useState(false)
  const [dashboardOverflow, setDashboardOverflow] = useState(NO_OVERFLOW)
  const loadedRefreshKey = useRef(refreshKey)
  const loadedEpochRef = useRef({ key: null, resources: new Set(), githubTier: 0 })
  const [workspaceLoads, setWorkspaceLoads] = useState({ owner: null, resources: {} })
  const [googleCalendarEvents, setGoogleCalendarEvents] = useState([])

  useEffect(() => {
    if (currentUserId) {
      autoPromptNotificationPermission()
    }
  }, [currentUserId])

  // Seed Header notifications from the shared /api/v1/bootstrap response (0 extra requests).
  useEffect(() => {
    let active = true
    if (!currentUserId) return () => { active = false }
    fetchBootstrap()
      .then((boot) => {
        if (!active || !boot?.notifications) return
        setNotifications((current) => (current.length ? current : boot.notifications.items ?? []))
        setPagination((current) => (
          current.notifications?.items ? current : { ...current, notifications: boot.notifications }
        ))
      })
      .catch(() => {})
    return () => { active = false }
  }, [currentUserId])

  useEffect(() => {
    if (!currentUserId) return undefined
    return whatsappSocket.subscribe((event) => {
      if (!event || event.type !== 'workspace_scheduled') return
      invalidateWorkspaceCache()
      if (event.notification) {
        setNotifications((prev) => [
          event.notification,
          ...prev.filter((item) => item.id !== event.notification.id),
        ])
      }
      const kinds = new Set((event.items || []).map((item) => item.kind))
      if (kinds.has('todo')) {
        loadTodos().then(setTasks).catch(() => {})
      }
      if (kinds.has('job')) {
        loadJobs().then((page) => setJobs(page.items || [])).catch(() => {})
      }
      if (kinds.has('hackathon')) {
        loadHackathons().then((page) => setHackathons(page.items || [])).catch(() => {})
      }
    })
  }, [currentUserId])

  const {
    importedIcsCalendars,
    setImportedIcsCalendars,
    importedIcsEvents,
    setImportedIcsEvents,
    calendarEventIndex,
  } = useCalendarData({
    tasks,
    contestSites,
    hackathons,
    projects,
    jobs,
    payments,
    googleCalendarEvents,
    setNotifications,
  })

  const recordLoad = useCallback((ownerId, keys, error = null) => {
    setWorkspaceLoads(({ owner, resources }) => {
      const next = owner === ownerId ? { ...resources } : {}
      for (const key of keys) {
        next[key] = { error, refreshedAt: error ? next[key]?.refreshedAt : new Date() }
      }
      return { owner: ownerId, resources: next }
    })
  }, [])

  const applyOverview = useCallback((ownerId, overview) => {
    const jobsItems = (overview.jobs?.items ?? []).map((item) => { try { return mapJob(item) } catch { return null } }).filter(Boolean)
    const projectsItems = (overview.projects?.items ?? []).map((item) => { try { return mapProject(item) } catch { return null } }).filter(Boolean)
    const hackItems = (overview.hackathons?.items ?? []).map((item) => { try { return mapHackathon(item) } catch { return item } })
    const todoItems = (overview.todos?.items ?? []).map(mapTodoFromApi)
    const docItems = (overview.documents?.items ?? []).map(mapDocumentFromApi)
    const paymentItems = (overview.payments?.items ?? []).map(mapPaymentFromApi)
    setJobs(jobsItems)
    setHackathons(hackItems)
    setNotifications(overview.notifications?.items ?? [])
    setContestSites(groupContestItems(overview.contests?.items))
    setTasks((current) => (loadedEpochRef.current.resources.has('todos-all') ? current : todoItems))
    setDocuments(docItems)
    if (overview.payments?.items) setPayments(paymentItems)
    setDashboardOverflow(overviewOverflow(overview, readEnabledPlatforms()))
    setPagination({
      jobs: overview.jobs ?? {},
      projects: overview.projects ?? {},
      hackathons: overview.hackathons ?? {},
      notifications: overview.notifications ?? {},
      contests: overview.contests ?? {},
    })
    setProjects((current) => [...projectsItems, ...current.filter((project) => project.source === 'github')])
    const loadedKeys = ['jobs', 'projects', 'hackathons', 'notifications', 'contests', 'todos', 'documents']
    if (overview.payments?.items) loadedKeys.push('payments')
    recordLoad(ownerId, loadedKeys)
    const epochSet = loadedEpochRef.current.resources
    for (const k of ['overview', 'jobs', 'projects', 'hackathons', 'notifications', 'contests', 'documents']) {
      epochSet.add(k)
    }
    if (overview.payments?.items) epochSet.add('payments')
  }, [recordLoad])

  // Page-scoped lazy workspace loading: fetch only what the active page needs,
  // and reuse already-hydrated resources within the current (user, refreshKey) epoch.
  useEffect(() => {
    let active = true
    let idleGcal = null
    if (loadedRefreshKey.current !== debouncedRefreshKey) {
      loadedRefreshKey.current = debouncedRefreshKey
      invalidateWorkspaceCache()
    }
    if (!currentUserId) {
      loadedEpochRef.current = { key: null, resources: new Set(), githubTier: 0 }
      setProjects([])
      setWorkspaceLoads({ owner: null, resources: {} })
      setDocuments([])
      setGoogleCalendarEvents([])
      setJobs([])
      setHackathons([])
      setPayments([])
      setNotifications([])
      setContestSites([])
      setTasks([])
      return () => { active = false }
    }

    const epochKey = `${currentUserId}:${debouncedRefreshKey}`
    if (loadedEpochRef.current.key !== epochKey) {
      loadedEpochRef.current = { key: epochKey, resources: new Set(), githubTier: 0 }
    }
    const loaded = loadedEpochRef.current.resources
    const needed = PAGE_RESOURCE_NEEDS[activePage] || []
    if (!needed.length) return () => { active = false }

    const fetchResource = async (key, load, apply) => {
      try {
        const data = await load()
        if (!active) return
        apply(data)
        loaded.add(key)
        recordLoad(currentUserId, [key])
      } catch (error) {
        if (active) recordLoad(currentUserId, [key], error)
      }
    }

    const fetchPage = (key, load, apply) => fetchResource(key, load, (page) => {
      apply(page.items ?? [])
      setPagination((current) => ({ ...current, [key]: page }))
    })

    const fetchCalendar = () => fetchResource('calendar', loadGoogleCalendarData, ({ events }) => {
      setGoogleCalendarEvents(Array.isArray(events) ? events : [])
    })

    if (needed.includes('overview') && !loaded.has('overview')) {
      // Paint synchronously from session SWR snapshot if present before network finishes.
      const cachedOverview = readCachedResponse('/dashboard-overview?limit=20')
      if (cachedOverview) applyOverview(currentUserId, cachedOverview)

      loadDashboardOverview()
        .then((overview) => {
          if (!active) return
          applyOverview(currentUserId, overview)
          if (!overview.payments?.items && !loaded.has('payments')) {
            void fetchResource('payments', loadPayments, setPayments)
          }
        })
        .catch((error) => {
          if (!active) return
          console.error('Dashboard overview failed, falling back to granular loads:', error)
          setDashboardOverflow(NO_OVERFLOW)
          void fetchResource('payments', loadPayments, setPayments)
          void fetchResource('documents', loadDocuments, setDocuments)
          void fetchResource('todos', loadTodos, setTasks)
          void fetchPage('jobs', loadJobs, setJobs)
          void fetchPage('hackathons', loadHackathons, setHackathons)
          void fetchPage('notifications', loadNotifications, setNotifications)
          void fetchPage('contests', loadContests, (items) => setContestSites(groupContestItems(items)))
          void fetchPage('projects', loadProjects, (items) => {
            setProjects((current) => [...items, ...current.filter((project) => project.source === 'github')])
          })
        })
    }

    if (needed.includes('calendar') && !loaded.has('calendar')) {
      if (activePage === 'dashboard') {
        idleGcal = window.requestIdleCallback
          ? window.requestIdleCallback(fetchCalendar, { timeout: 2000 })
          : window.setTimeout(fetchCalendar, 800)
      } else {
        void fetchCalendar()
      }
    }

    if (needed.includes('todos-all') && !loaded.has('todos-all')) {
      void fetchResource('todos-all', loadTodos, (items) => {
        setTasks(items)
        recordLoad(currentUserId, ['todos'])
      })
    }
    if (needed.includes('documents') && !loaded.has('documents')) {
      void fetchResource('documents', loadDocuments, setDocuments)
    }
    if (needed.includes('jobs') && !loaded.has('jobs')) {
      void fetchPage('jobs', loadJobs, setJobs)
    }
    if (needed.includes('hackathons') && !loaded.has('hackathons')) {
      void fetchPage('hackathons', loadHackathons, setHackathons)
    }
    if (needed.includes('contests') && !loaded.has('contests')) {
      void fetchPage('contests', loadContests, (items) => setContestSites(groupContestItems(items)))
    }
    if (needed.includes('projects') && !loaded.has('projects')) {
      void fetchPage('projects', loadProjects, (items) => {
        setProjects((current) => [...items, ...current.filter((project) => project.source === 'github')])
      })
    }

    return () => {
      active = false
      if (idleGcal !== null) {
        try {
          if (typeof idleGcal === 'number' && window.cancelIdleCallback) window.cancelIdleCallback(idleGcal)
          else window.clearTimeout(idleGcal)
        } catch (error) {
          console.debug('Could not cancel the calendar load:', error)
        }
      }
    }
  }, [currentUserId, debouncedRefreshKey, activePage, applyOverview, recordLoad])

  // On-demand hydration for Cmd+K global search when opened on a non-workspace page.
  const ensureSearchDataLoaded = useCallback(() => {
    if (!currentUserId) return
    const loaded = loadedEpochRef.current.resources
    if (loaded.has('overview')) return
    loadDashboardOverview()
      .then((overview) => applyOverview(currentUserId, overview))
      .catch(() => {})
  }, [currentUserId, applyOverview])

  const loadMore = async (type) => {
    const page = pagination[type]
    if (!page?.has_more || loadingMore) return
    setLoadingMore(true)
    try {
      const loaders = { jobs: loadJobs, projects: loadProjects, hackathons: loadHackathons, notifications: loadNotifications, contests: loadContests }
      const next = await loaders[type](page.next_cursor)
      setPagination((current) => ({ ...current, [type]: next }))
      if (type === 'jobs') setJobs((current) => [...current, ...next.items])
      if (type === 'projects') setProjects((current) => [...current.filter((item) => item.source === 'github'), ...next.items])
      if (type === 'hackathons') setHackathons((current) => [...current, ...next.items])
      if (type === 'notifications') {
        setNotifications((current) => [...current, ...next.items])
        const unread = next.items.filter((item) => item.unread).length
        setDashboardOverflow((current) => ({ ...current, unreadNotifications: Math.max(0, current.unreadNotifications - unread) }))
      }
      if (type === 'contests') setContestSites((current) => {
        const result = current.map((site) => ({ ...site, contests: [...site.contests] }))
        next.items.forEach((contest) => {
          const site = result.find((item) => item.id === contest.platformId)
          if (site) site.contests.push(contest)
          else result.push({ id: contest.platformId, name: contest.platformId, shortName: contest.platformId.slice(0, 2).toUpperCase(), description: 'Upcoming contests.', contests: [contest] })
        })
        return result
      })
    } finally { setLoadingMore(false) }
  }

  // Competitive Coding Stats Fetch — only on stats page, gated by uid (stable)
  useEffect(() => {
    let active = true
    if (!currentUserId || activePage !== 'stats') {
      return () => { active = false }
    }
    const codingPlatforms = ['codeforces', 'codechef', 'leetcode']
    codingPlatforms.forEach((platform) => {
      loadPlatformCodingStats(platform)
        .then((stats) => {
          if (active) {
            setCodingStats((current) => ({ ...current, [platform]: stats }))
          }
        })
        .catch((error) => {
          console.error(`Could not load ${platform} statistics:`, error)
          if (active) {
            setCodingStats((current) => ({ ...current, [platform]: {} }))
          }
        })
    })
    return () => { active = false }
  }, [currentUserId, activePage])

  // GitHub Data Fetch — only on pages that render repositories or GitHub stats.
  useEffect(() => {
    let active = true
    let timeoutId
    if (!currentUserId) {
      setProjects([])
      setCodingStats((current) => ({ ...current, github: {} }))
      return () => { active = false }
    }
    const targetTier = GITHUB_FULL_PAGES.has(activePage) ? 100 : activePage === 'dashboard' ? 3 : 0
    if (targetTier === 0 || loadedEpochRef.current.githubTier >= targetTier) {
      return () => { active = false }
    }
    const run = () =>
      loadGithubData(targetTier, targetTier === 100)
        .then((data) => {
          if (!active) return
          loadedEpochRef.current.githubTier = Math.max(loadedEpochRef.current.githubTier, targetTier)
          setCodingStats((current) => ({ ...current, github: data.github ?? {} }))
          const githubProjects = (data.repositories ?? []).map((repository) => ({
            id: `github-${repository.owner.login}-${repository.name}`,
            name: repository.name,
            description: repository.description || 'No repository description.',
            status: repository.isArchived ? 'Completed' : 'Active',
            progress: repository.isArchived ? 100 : 0,
            updatedAt: repository.pushedAt,
            members: 1,
            technologies: repository.primaryLanguage ? [repository.primaryLanguage.name] : [],
            githubUrl: repository.url,
            liveUrl: repository.homepageUrl || repository.url,
            private: repository.isPrivate,
            stars: repository.stargazerCount,
            forks: repository.forkCount,
            source: 'github',
          }))
          setProjects((current) => [
            ...current.filter((project) => project.source === 'manual'),
            ...githubProjects,
          ])
        })
        .catch((error) => {
          console.error('Could not load GitHub data:', error)
          if (active) {
            setProjects((current) => current.filter((project) => project.source === 'manual'))
            setCodingStats((current) => ({ ...current, github: {} }))
          }
        })
    timeoutId = window.setTimeout(run, activePage === 'dashboard' ? 600 : 0)
    return () => {
      active = false
      window.clearTimeout(timeoutId)
    }
  }, [currentUserId, activePage, debouncedRefreshKey])

  return {
    projects,
    setProjects,
    jobs,
    setJobs,
    documents,
    setDocuments,
    codingStats,
    setCodingStats,
    tasks,
    setTasks,
    notifications,
    setNotifications,
    contestSites,
    setContestSites,
    hackathons,
    setHackathons,
    googleCalendarEvents,
    setGoogleCalendarEvents,
    importedIcsCalendars,
    setImportedIcsCalendars,
    importedIcsEvents,
    setImportedIcsEvents,
    calendarEventIndex,
    pagination,
    dashboardOverflow,
    loadingMore,
    workspaceLoads: workspaceLoads.owner === currentUserId ? workspaceLoads.resources : {},
    loadMore,
    ensureSearchDataLoaded,
  }
}
