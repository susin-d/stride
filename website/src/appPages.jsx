/* eslint-disable react/only-export-components -- lazy page wrappers, not components */
import { lazy } from 'react'

// Lazy app pages — moved out of App.jsx (Wave F closeout) so the root stays
// under the module limit. Code-split chunks are unchanged: one chunk per page.
const DashboardPage = lazy(() => import('./pages/DashboardPage').then((m) => ({ default: m.DashboardPage })))
const DocumentsPage = lazy(() => import('./pages/DocumentsPage').then((m) => ({ default: m.DocumentsPage })))
const DocumentOpenerPage = lazy(() => import('./pages/DocumentOpenerPage').then((m) => ({ default: m.DocumentOpenerPage })))
const HackathonDetailPage = lazy(() => import('./pages/HackathonDetailPage').then((m) => ({ default: m.HackathonDetailPage })))
const ProjectsPage = lazy(() => import('./pages/ProjectsPage').then((m) => ({ default: m.ProjectsPage })))
const ProjectDetailPage = lazy(() => import('./pages/ProjectDetailPage').then((m) => ({ default: m.ProjectDetailPage })))
const SettingPage = lazy(() => import('./pages/SettingPage').then((m) => ({ default: m.SettingPage })))
const TodoPage = lazy(() => import('./pages/TodoPage').then((m) => ({ default: m.TodoPage })))
const TrashPage = lazy(() => import('./pages/TrashPage').then((m) => ({ default: m.TrashPage })))
const PaymentsPage = lazy(() => import('./pages/PaymentsPage').then((m) => ({ default: m.PaymentsPage })))
const WatchlistPage = lazy(() => import('./pages/WatchlistPage').then((m) => ({ default: m.WatchlistPage })))
const WatchlistDetailPage = lazy(() => import('./pages/WatchlistDetailPage').then((m) => ({ default: m.WatchlistDetailPage })))
const WatchlistEntityPage = lazy(() => import('./pages/WatchlistEntityPage').then((m) => ({ default: m.WatchlistEntityPage })))
const EvePage = lazy(() => import('./pages/EvePage').then((m) => ({ default: m.EvePage })))
const WorkspacePage = lazy(() => import('./pages/WorkspacePage').then((m) => ({ default: m.WorkspacePage })))
const SchedulerHubPage = lazy(() => import('./pages/SchedulerHubPage').then((m) => ({ default: m.SchedulerHubPage })))
const InboxPage = lazy(() => import('./pages/InboxPage').then((m) => ({ default: m.InboxPage })))
const OpportunitiesPage = lazy(() => import('./pages/OpportunitiesPage').then((m) => ({ default: m.OpportunitiesPage })))

export function buildAppPages({
  activeUser,
  calendarEventIndex,
  callCenter,
  codingStats,
  contestSites,
  creationIntent,
  dashboardOverflow,
  documents,
  setDocuments,
  eveChatId,
  eveChatKey,
  googleCalendarEvents,
  hackathons,
  setHackathons,
  importedIcsCalendars,
  setImportedIcsCalendars,
  importedIcsEvents,
  setImportedIcsEvents,
  jobs,
  setJobs,
  loadingMore,
  loadMore,
  navigate,
  navigateWorkspace,
  notifications,
  setNotificationsOpen,
  openEveChat,
  openProject,
  pagination,
  projects,
  setProjects,
  requestCreation,
  selectedDocument,
  selectedHackathon,
  selectedProject,
  selectedWatchlistId,
  setContestSites,
  setGoogleCalendarEvents,
  setSessionUser,
  setWorkspaceRefreshKey,
  tasks,
  setTasks,
  userProfile,
  handleSignOut,
}) {
  const renderSchedulerHub = (initialTab) => (
    <SchedulerHubPage
      initialTab={initialTab}
      userId={activeUser?.uid}
      onTasksChanged={() => setWorkspaceRefreshKey((current) => current + 1)}
      eventsByDate={calendarEventIndex}
      googleCalendarEvents={googleCalendarEvents}
      importedIcsCalendars={importedIcsCalendars}
      setImportedIcsCalendars={setImportedIcsCalendars}
      importedIcsEvents={importedIcsEvents}
      setImportedIcsEvents={setImportedIcsEvents}
      onNavigate={navigateWorkspace}
    />
  )

  const renderInboxHub = (initialTab) => (
    <InboxPage
      initialTab={initialTab}
      callCenter={callCenter}
      user={userProfile}
      onNavigate={navigateWorkspace}
    />
  )

  const renderEve = (activeSubpage) => (
    <EvePage
      activeSubpage={activeSubpage}
      callCenter={callCenter}
      onNavigate={navigateWorkspace}
      onWorkspaceChanged={() => setWorkspaceRefreshKey((current) => current + 1)}
      chatResetKey={eveChatKey}
      chatId={eveChatId}
      onOpenChat={openEveChat}
    />
  )

  const renderOpportunitiesHub = (initialTab) => (
    <OpportunitiesPage
      initialTab={initialTab}
      jobs={jobs}
      setJobs={setJobs}
      documents={documents}
      creationIntent={creationIntent}
      jobsCanLoadMore={pagination.jobs.has_more}
      hackathonsCanLoadMore={pagination.hackathons.has_more}
      loadingMore={loadingMore}
      onLoadMoreJobs={() => loadMore('jobs')}
      onLoadMoreHackathons={() => loadMore('hackathons')}
      hackathons={hackathons}
      setHackathons={setHackathons}
      onOpenHackathon={(hackathonId) => navigate('hackathon-detail', { hackathonId })}
      contestSites={contestSites}
      codingStats={codingStats}
      projects={projects}
      onNavigate={navigateWorkspace}
    />
  )

  const renderSettingsHub = (initialCategory = '') => (
    <SettingPage
      initialCategory={initialCategory}
      user={userProfile}
      onNavigate={navigateWorkspace}
      onGoogleCalendarsChange={setGoogleCalendarEvents}
      onHackathonsChange={setHackathons}
      onContestSitesChange={setContestSites}
      importedIcsCalendars={importedIcsCalendars}
      setImportedIcsCalendars={setImportedIcsCalendars}
      importedIcsEvents={importedIcsEvents}
      setImportedIcsEvents={setImportedIcsEvents}
      onSignOut={handleSignOut}
    />
  )

  return {
    dashboard: (
      <DashboardPage
        tasks={tasks}
        setTasks={setTasks}
        projects={projects}
        jobs={jobs}
        documents={documents}
        contestSites={contestSites}
        hackathons={hackathons}
        notifications={notifications}
        calendarEventIndex={calendarEventIndex}
        overflow={dashboardOverflow}
        repositoryCount={codingStats.github?.repositories}
        onNavigate={navigateWorkspace}
        onCreate={requestCreation}
        onOpenNotifications={() => setNotificationsOpen(true)}
      />
    ),
    scheduler: renderSchedulerHub('timetable'),
    calendar: renderSchedulerHub('calendar'),
    sources: renderSchedulerHub('sources'),
    eve: renderEve('chat'),
    'eve-chat': renderEve('chat'),
    'eve-sessions': renderEve('sessions'),
    'eve-skills': renderEve('skills'),
    'eve-memory': renderEve('memory'),
    'eve-call': renderEve('call'),
    'eve-schedules': renderEve('schedules'),
    todo: <TodoPage tasks={tasks} setTasks={setTasks} createIntent={creationIntent} />,
    payments: <PaymentsPage />,
    watchlist: (
      <WatchlistPage
        key={activeUser?.uid}
        onOpenTitle={(watchlistId) => navigate('watchlist-detail', { watchlistId })}
      />
    ),
    'watchlist-detail': (
      <WatchlistDetailPage
        key={`${activeUser?.uid ?? ''}:${selectedWatchlistId ?? ''}`}
        watchlistId={selectedWatchlistId}
        onBack={() => navigateWorkspace('watchlist')}
        onOpenTitle={(watchlistId) => navigate('watchlist-detail', { watchlistId })}
        onOpenEntity={(entityType, entityId) => navigate('watchlist-entity', { entityType, entityId })}
      />
    ),
    'watchlist-entity': (
      <WatchlistEntityPage
        key={`${activeUser?.uid ?? ''}:${selectedWatchlistId ?? ''}`}
        entityKey={selectedWatchlistId}
        onBack={() => {
          if (window.history.length > 1) window.history.back()
          else navigateWorkspace('watchlist')
        }}
        onOpenTitle={(watchlistId) => navigate('watchlist-detail', { watchlistId })}
      />
    ),
    opportunities: renderOpportunitiesHub('jobs'),
    jobs: renderOpportunitiesHub('jobs'),
    hackathons: renderOpportunitiesHub('hackathons'),
    compete: renderOpportunitiesHub('compete'),
    'competitive-coding': renderOpportunitiesHub('compete'),
    stats: renderOpportunitiesHub('stats'),
    'hackathon-detail': selectedHackathon ? (
      <HackathonDetailPage
        hackathon={selectedHackathon}
        onBack={() => navigateWorkspace('hackathons')}
        onSave={(updated) =>
          setHackathons((current) =>
            current.map((item) => (item.id === updated.id ? updated : item)),
          )
        }
        onDelete={(deletedId) =>
          setHackathons((current) =>
            current.filter((item) => item.id !== deletedId),
          )
        }
      />
    ) : (
      renderOpportunitiesHub('hackathons')
    ),
    projects: (
      <ProjectsPage
        projects={projects}
        setProjects={setProjects}
        onOpenProject={openProject}
        canLoadMore={pagination.projects.has_more}
        loadingMore={loadingMore}
        onLoadMore={() => loadMore('projects')}
      />
    ),
    documents: (
      <DocumentsPage documents={documents} setDocuments={setDocuments} createIntent={creationIntent} onOpenDocument={(documentId) => navigate('document-opener', { documentId })} />
    ),
    workspace: <WorkspacePage />,
    'document-opener': (
      <DocumentOpenerPage
        document={selectedDocument}
        onBack={() => navigateWorkspace('documents')}
      />
    ),
    'project-detail': selectedProject ? (
      <ProjectDetailPage
        key={selectedProject.id}
        project={selectedProject}
        onBack={() => navigateWorkspace('projects')}
        onSave={(updatedProject) =>
          setProjects((current) =>
            current.map((project) =>
              project.id === updatedProject.id ? updatedProject : project,
            ),
          )
        }
      />
    ) : (
      <ProjectsPage
        projects={projects}
        setProjects={setProjects}
        onOpenProject={openProject}
      />
    ),
    inbox: renderInboxHub('mails'),
    mails: renderInboxHub('mails'),
    whatsapp: renderInboxHub('whatsapp'),
    chats: renderInboxHub('chats'),
    calls: renderInboxHub('calls'),
    contacts: renderInboxHub('contacts'),
    setting: renderSettingsHub(),
    trash: <TrashPage onRestored={() => setWorkspaceRefreshKey((current) => current + 1)} />,
    profile: renderSettingsHub('settings-category-profile'),
    themes: renderSettingsHub('settings-category-themes'),
    usage: renderSettingsHub('settings-category-usage'),
  }
}
