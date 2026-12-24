import '../styles/pages/dashboard.css'
import '../styles/pages/dashboard-customize.css'
import { useEffect, useMemo, useRef, useState } from 'react'
import {
  ChevronDown,
  LayoutGrid,
  Plus,
  SlidersHorizontal,
} from 'lucide-react'
import { EmptyState, PageTemplate } from '../components/ui'
import { useDashboardPreferences } from './dashboard/useDashboardPreferences'
import { calendarDateKey } from '../utils/calendarEvents'
import { sortDayEvents, timelineRows, upcomingDays } from '../dashboard/cardData'
import { DASHBOARD_SECTIONS } from '../dashboard/dashboardConfig'
import { unloadedRepositories } from '../dashboard/overflow'
import { packTiles } from '../dashboard/packTiles'
import { WidgetCard } from './dashboard/WidgetCard'
import { HeadlineStats } from './dashboard/HeadlineStats'
import { ActivityCard } from './dashboard/cards/ActivityCard'
import { AlertsCard } from './dashboard/cards/AlertsCard'
import { ApplicationsCard } from './dashboard/cards/ApplicationsCard'
import { ContestsCard } from './dashboard/cards/ContestsCard'
import { HackathonsCard } from './dashboard/cards/HackathonsCard'
import { ProjectsCard } from './dashboard/cards/ProjectsCard'
import { TodayCard } from './dashboard/cards/TodayCard'
import { UpcomingCard } from './dashboard/cards/UpcomingCard'
import { TodoWidget } from './dashboard/TodoWidget'
import { DashboardCustomizePanel } from './dashboard/DashboardCustomizePanel'

const formatDate = (value, options = {}) =>
  new Date(value).toLocaleDateString(undefined, { month: 'short', day: 'numeric', ...options })

const UPCOMING_DAY_COUNT = 7

const calendarEventDestinations = {
  task: 'todo',
  contest: 'compete',
  hackathon: 'hackathons',
  project: 'projects',
  job: 'jobs',
  'google-calendar': 'calendar',
  'ics-calendar': 'calendar',
}

export function DashboardPage({
  tasks,
  setTasks,
  projects,
  jobs,
  documents,
  contestSites,
  hackathons,
  notifications,
  calendarEventIndex,
  overflow,
  repositoryCount,
  onNavigate,
  onCreate,
  onOpenNotifications,
}) {
  const {
    hiddenWidgetIds, density, setDensity, widgetLayout, layoutAnnouncement,
    toggleWidget, resetDashboard, applyPlanningLayout, moveWidget, updateWidget,
  } = useDashboardPreferences()
  const [customizeOpen, setCustomizeOpen] = useState(false)
  const [createOpen, setCreateOpen] = useState(false)
  const createRef = useRef(null)

  const todayKey = calendarDateKey(new Date())
  const todayEvents = useMemo(
    () => sortDayEvents(calendarEventIndex.get(todayKey) ?? [], todayKey),
    [calendarEventIndex, todayKey],
  )
  const openTasksCount = useMemo(() => tasks.filter((task) => !task.completed).length, [tasks])
  const unreadCount = useMemo(() => notifications.filter((notification) => notification.unread).length + overflow.unreadNotifications, [notifications, overflow])
  const projectCount = projects.length + overflow.projects + unloadedRepositories(projects, repositoryCount)
  const jobCount = Object.values(overflow.jobsByStatus).reduce((sum, count) => sum + count, jobs.length)

  const nextDays = useMemo(
    () => upcomingDays(calendarEventIndex, todayKey, UPCOMING_DAY_COUNT),
    [calendarEventIndex, todayKey],
  )

  const contests = useMemo(
    () =>
      contestSites
        .flatMap((site) =>
          site.contests.map((contest) => ({ ...contest, site: site.name })),
        )
        .sort((a, b) => new Date(a.startsAt) - new Date(b.startsAt)),
    [contestSites],
  )

  const activityFeed = useMemo(() => {
    const entries = [
      ...documents.map((document) => ({
        id: `document-${document.id}`,
        title: document.name,
        meta: `${document.type} · ${document.size}`,
        date: document.modifiedAt,
        destination: 'documents',
      })),
      ...projects.map((project) => ({
        id: `project-${project.id}`,
        title: project.name,
        meta: `Project · ${project.progress}%`,
        date: project.updatedAt,
        destination: 'project-detail',
        destinationId: project.id,
      })),
      ...jobs.map((job) => ({
        id: `job-${job.id}`,
        title: job.role,
        meta: job.company,
        date: job.appliedDate,
        destination: 'jobs',
      })),
    ]
    return entries
      .filter(({ date }) => date && !Number.isNaN(new Date(date).getTime()))
      .sort((a, b) => new Date(b.date) - new Date(a.date))
      .map((entry) => ({ ...entry, badge: formatDate(entry.date) }))
  }, [documents, projects, jobs])

  const [now, setNow] = useState(() => new Date())
  useEffect(() => {
    const timer = setInterval(() => setNow(new Date()), 15000)
    return () => clearInterval(timer)
  }, [])

  const greetingHour = now.getHours()
  const greeting =
    greetingHour < 5
      ? 'Up late'
      : greetingHour < 12
        ? 'Good morning'
        : greetingHour < 17
          ? 'Good afternoon'
          : greetingHour < 22
            ? 'Good evening'
            : 'Good night'
  const todayLabel = now.toLocaleDateString(undefined, { weekday: 'long', month: 'long', day: 'numeric' })
  const timeLabel = now.toLocaleTimeString(undefined, { hour: 'numeric', minute: '2-digit' })

  useEffect(() => {
    const closeMenu = (event) => {
      if (!createRef.current?.contains(event.target)) setCreateOpen(false)
    }
    document.addEventListener('mousedown', closeMenu)
    return () => document.removeEventListener('mousedown', closeMenu)
  }, [])

  const createAction = (type) => {
    setCreateOpen(false)
    if (type === 'calendar') onNavigate('calendar')
    else onCreate(type)
  }

  const openEvent = (event) => onNavigate(calendarEventDestinations[event.type] ?? 'calendar')

  const widgetContent = {
    today: {
      total: todayEvents.length,
      body: <TodayCard events={todayEvents} now={now} onOpenEvent={openEvent} />,
    },
    todo: {
      total: openTasksCount,
      body: <TodoWidget tasks={tasks} unloadedDone={overflow.completedTasks} setTasks={setTasks} formatDate={formatDate} />,
    },
    projects: {
      total: projectCount,
      isEmpty: !projects.length,
      body: <ProjectsCard projects={projects} onOpenProject={(id) => onNavigate('project-detail', id)} />,
    },
    calendar: {
      isEmpty: !nextDays.length,
      body: <UpcomingCard days={nextDays} now={now} onOpenEvent={openEvent} />,
    },
    jobs: {
      total: jobCount,
      isEmpty: !jobs.length,
      body: <ApplicationsCard jobs={jobs} unloaded={overflow.jobsByStatus} onOpen={() => onNavigate('jobs')} />,
    },
    'competitive-coding': {
      total: contests.length + overflow.contests,
      isEmpty: !contests.length,
      body: <ContestsCard contests={contests} now={now} onOpen={() => onNavigate('compete')} />,
    },
    hackathons: {
      total: hackathons.length + overflow.hackathons,
      isEmpty: !timelineRows(hackathons, now).rows.length,
      body: <HackathonsCard hackathons={hackathons} now={now} onOpenHackathon={(id) => onNavigate('hackathon-detail', id)} />,
    },
    documents: {
      isEmpty: !activityFeed.length,
      body: <ActivityCard entries={activityFeed} now={now} onNavigate={onNavigate} />,
    },
    notifications: {
      total: unreadCount,
      isEmpty: !notifications.length,
      body: <AlertsCard notifications={notifications} onOpen={onOpenNotifications} />,
    },
  }

  const tiles = packTiles(
    DASHBOARD_SECTIONS.flatMap(({ id }) => widgetLayout.filter((widget) => widget.section === id))
      .filter(({ id }) => !hiddenWidgetIds.includes(id))
      .map((definition) => ({
        ...definition,
        width: definition.width ?? (definition.id === 'today' ? 'wide' : undefined),
        isEmpty: Boolean(widgetContent[definition.id].isEmpty),
      })),
  )

  return (
    <PageTemplate
      title="Dashboard"
      className={`dashboard-density-${density}`}
      header={
        <header className="dashboard-heading">
          <div className="dashboard-greeting">
            <h2>{greeting}.</h2>
            <p className="dashboard-date">{todayLabel} · {timeLabel}</p>
          </div>
          <HeadlineStats
            stats={[
              { id: 'tasks', value: openTasksCount, label: 'open tasks', onOpen: () => onNavigate('todo') },
              { id: 'events', value: todayEvents.length, label: 'on today', onOpen: () => onNavigate('calendar') },
              { id: 'projects', value: projectCount, label: 'projects', onOpen: () => onNavigate('projects') },
              { id: 'alerts', value: unreadCount, label: 'unread alerts', onOpen: onOpenNotifications },
            ]}
          />
          <div className="dashboard-heading-actions">
            <button className="secondary-button" type="button" onClick={() => setCustomizeOpen(true)}>
              <SlidersHorizontal size={16} /> Customize
            </button>
            <div className="dashboard-create" ref={createRef}>
              <button className="primary-button" type="button" onClick={() => setCreateOpen((open) => !open)}>
                <Plus size={17} /> Create new <ChevronDown size={15} />
              </button>
              {createOpen && (
                <div className="dashboard-create-menu">
                  <button type="button" onClick={() => createAction('todo')}>Add Todo</button>
                  <button type="button" onClick={() => createAction('job')}>Add Job</button>
                  <button type="button" onClick={() => createAction('document')}>Upload Document</button>
                  <button type="button" onClick={() => createAction('calendar')}>Open Calendar</button>
                </div>
              )}
            </div>
          </div>
        </header>
      }
      overlays={
        <DashboardCustomizePanel
          isOpen={customizeOpen}
          onClose={() => setCustomizeOpen(false)}
          hiddenWidgetIds={hiddenWidgetIds}
          onToggleWidget={toggleWidget}
          density={density}
          onChangeDensity={setDensity}
          onReset={resetDashboard}
          onPlanning={applyPlanningLayout}
          layout={widgetLayout}
          announcement={layoutAnnouncement}
          onMove={moveWidget}
          onUpdate={updateWidget}
        />
      }
    >
      {tiles.length === 0 ? (
        <EmptyState
          icon={LayoutGrid}
          title="All dashboard cards are hidden"
          description="Restore the default cards or customize which widgets appear here."
          action={<button type="button" className="secondary-button" onClick={resetDashboard}>Restore default cards</button>}
        />
      ) : (
        <div className="dashboard-bento">
          <div className="dashboard-tiles">
            {tiles.map((tile) => (
              <WidgetCard
                key={tile.id}
                definition={tile}
                total={widgetContent[tile.id].total}
                onOpen={() => (tile.id === 'notifications' ? onOpenNotifications() : onNavigate(tile.destination))}
              >
                {widgetContent[tile.id].body}
              </WidgetCard>
            ))}
          </div>
        </div>
      )}
    </PageTemplate>
  )
}
