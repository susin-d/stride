import { useEffect, useRef, useState } from 'react'
import { loadDocuments, mapDocumentFromApi } from '../lib/documentsApi'
import { loadPlatformCodingStats } from '../lib/codingStatsApi'
import { loadGithubData } from '../lib/githubApi'
import { loadTodos, mapTodoFromApi } from '../lib/todosApi'
import { loadPayments } from '../lib/paymentsApi'
import { loadGoogleCalendarData } from '../lib/googleCalendar'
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

function useDebouncedValue(value, delayMs) {
  const [debounced, setDebounced] = useState(value)
  useEffect(() => {
    const id = window.setTimeout(() => setDebounced(value), delayMs)
    return () => window.clearTimeout(id)
  }, [value, delayMs])
  return debounced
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
  const [workspaceLoads, setWorkspaceLoads] = useState({ owner: null, resources: {} })
  const [googleCalendarEvents, setGoogleCalendarEvents] = useState([])

  useEffect(() => {
    if (currentUserId) {
      autoPromptNotificationPermission()
    }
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

  // Consolidated workspace fetch — dashboard uses single /dashboard-overview (ADR 0053),
  // list pages keep granular staggered loads to preserve limit=20 + pagination contracts.
  useEffect(() => {
    let active = true
    if (loadedRefreshKey.current !== debouncedRefreshKey) {
      // Something changed on the server; responses loaded before are out of date
      loadedRefreshKey.current = debouncedRefreshKey
      invalidateWorkspaceCache()
    }
    if (!currentUserId) {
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

    const recordLoad = (keys, error = null) => {
      if (!active) return
      setWorkspaceLoads(({ owner, resources }) => {
        const next = owner === currentUserId ? { ...resources } : {}
        for (const key of keys) {
          next[key] = { error, refreshedAt: error ? next[key]?.refreshedAt : new Date() }
        }
        return { owner: currentUserId, resources: next }
      })
    }

    const staggered = (fn, delayMs) =>
      new Promise((resolve, reject) => {
        window.setTimeout(() => {
          Promise.resolve()
            .then(fn)
            .then(resolve)
            .catch(reject)
        }, delayMs)
      })

    const readEnabledPlatforms = () => {
      try { return JSON.parse(localStorage.getItem(ENABLED_PLATFORMS_KEY) ?? '["codeforces","codechef","leetcode"]') } catch { return ['codeforces', 'codechef', 'leetcode'] }
    }

    const groupContestItems = (rawItems) => {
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

    const applyOverview = (overview) => {
      if (!active) return
      const jobsItems = (overview.jobs?.items ?? []).map((item) => { try { return mapJob(item) } catch { return null } }).filter(Boolean)
      const projectsItems = (overview.projects?.items ?? []).map((item) => { try { return mapProject(item) } catch { return null } }).filter(Boolean)
      const hackItems = (overview.hackathons?.items ?? []).map((item) => { try { return mapHackathon(item) } catch { return item } })
      const todoItems = (overview.todos?.items ?? []).map(mapTodoFromApi)
      const docItems = (overview.documents?.items ?? []).map(mapDocumentFromApi)
      setJobs(jobsItems)
      setHackathons(hackItems)
      setNotifications(overview.notifications?.items ?? [])
      setContestSites(groupContestItems(overview.contests?.items))
      setTasks(todoItems)
      setDocuments(docItems)
      setDashboardOverflow(overviewOverflow(overview, readEnabledPlatforms()))
      setPagination({
        jobs: overview.jobs ?? {},
        projects: overview.projects ?? {},
        hackathons: overview.hackathons ?? {},
        notifications: overview.notifications ?? {},
        contests: overview.contests ?? {},
      })
      setProjects((current) => [...projectsItems, ...current.filter((project) => project.source === 'github')])
      recordLoad(['jobs', 'projects', 'hackathons', 'notifications', 'contests', 'todos', 'documents'])
    }

    const fetchResource = async (key, load, apply) => {
      try {
        const data = await load()
        if (!active) return
        apply(data)
        recordLoad([key])
      } catch (error) {
        recordLoad([key], error)
      }
    }

    const fetchCalendar = () => fetchResource('calendar', loadGoogleCalendarData, ({ events }) => {
      setGoogleCalendarEvents(Array.isArray(events) ? events : [])
    })
    const fetchPayments = () => fetchResource('payments', loadPayments, setPayments)

    const fetchPage = (key, load, apply) => fetchResource(key, load, (page) => {
      apply(page.items ?? [])
      setPagination((current) => ({ ...current, [key]: page }))
    })

    const loadGranularFallback = () => {
      setDashboardOverflow(NO_OVERFLOW)
      void fetchCalendar()
      void fetchPayments()
      void fetchResource('documents', loadDocuments, setDocuments)
      void fetchResource('todos', () => staggered(loadTodos, 120), setTasks)
      void fetchPage('jobs', loadJobs, setJobs)
      void fetchPage('hackathons', () => staggered(loadHackathons, 150), setHackathons)
      void fetchPage('notifications', () => staggered(loadNotifications, 300), setNotifications)
      void fetchPage('contests', () => staggered(loadContests, 300), (items) => setContestSites(groupContestItems(items)))
      void fetchPage('projects', () => staggered(loadProjects, 450), (items) => {
        setProjects((current) => [...items, ...current.filter((project) => project.source === 'github')])
      })
    }

    if (activePage === 'dashboard') {
      const idleGcal = window.requestIdleCallback
        ? window.requestIdleCallback(fetchCalendar, { timeout: 2000 })
        : window.setTimeout(fetchCalendar, 800)
      void fetchPayments()
      loadDashboardOverview()
        .then(applyOverview)
        .catch((error) => {
          console.error('Dashboard overview failed, falling back to granular loads:', error)
          loadGranularFallback()
        })
      return () => {
        active = false
        try {
          if (typeof idleGcal === 'number' && window.cancelIdleCallback) window.cancelIdleCallback(idleGcal)
          else window.clearTimeout(idleGcal)
        } catch (error) {
          console.debug('Could not cancel the calendar load:', error)
        }
      }
    }

    loadGranularFallback()
    return () => { active = false }
  }, [currentUserId, debouncedRefreshKey, activePage])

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
      return () => {
        active = false
      }
    }
    const codingPlatforms = ['codeforces', 'codechef', 'leetcode']
    codingPlatforms.forEach((platform) => {
      loadPlatformCodingStats(platform)
        .then((stats) => {
          if (active) {
            setCodingStats((current) => ({
              ...current,
              [platform]: stats,
            }))
          }
        })
        .catch((error) => {
          console.error(`Could not load ${platform} statistics:`, error)
          if (active) {
            setCodingStats((current) => ({ ...current, [platform]: {} }))
          }
        })
    })
    return () => {
      active = false
    }
  }, [currentUserId, activePage])

  // GitHub Data Fetch — dashboard only needs its three visible repositories;
  // Projects/Stats retain the full repository list.
  useEffect(() => {
    let active = true
    let timeoutId
    if (!currentUserId) {
      setProjects([])
      setCodingStats((current) => ({ ...current, github: {} }))
      return () => {
        active = false
      }
    }
    const run = () =>
      loadGithubData(activePage === 'dashboard' ? 3 : 100, activePage !== 'dashboard')
      .then((data) => {
        if (!active) return
        setCodingStats((current) => ({
          ...current,
          github: data.github ?? {},
        }))
        const githubProjects = (data.repositories ?? []).map((repository) => ({
          id: `github-${repository.owner.login}-${repository.name}`,
          name: repository.name,
          description: repository.description || 'No repository description.',
          status: repository.isArchived ? 'Completed' : 'Active',
          progress: repository.isArchived ? 100 : 0,
          updatedAt: repository.pushedAt,
          members: 1,
          technologies: repository.primaryLanguage
            ? [repository.primaryLanguage.name]
            : [],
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
          setProjects((current) =>
            current.filter((project) => project.source === 'manual'),
          )
          setCodingStats((current) => ({ ...current, github: {} }))
        }
      })
    timeoutId = window.setTimeout(run, 600)
    return () => {
      active = false
      window.clearTimeout(timeoutId)
    }
  }, [currentUserId, activePage])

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
  }
}
