import { lazy, Suspense } from 'react'
import { LoadingState, skeletonForPage } from '../components/ui'

const SchedulerPage = lazy(() => import('./SchedulerPage').then((m) => ({ default: m.SchedulerPage })))
const CalendarPage = lazy(() => import('./CalendarPage').then((m) => ({ default: m.CalendarPage })))
const SourcesPage = lazy(() => import('./SourcesPage').then((m) => ({ default: m.SourcesPage })))

export function SchedulerHubPage({
  initialTab = 'timetable',
  userId,
  onTasksChanged,
  eventsByDate,
  googleCalendarEvents,
  importedIcsCalendars,
  setImportedIcsCalendars,
  importedIcsEvents,
  setImportedIcsEvents,
  onNavigate,
}) {
  return (
    <Suspense fallback={<LoadingState message="Loading section…" skeleton variant={skeletonForPage(initialTab)} />}>
      {initialTab === 'timetable' && (
        <SchedulerPage key={userId} userId={userId} onTasksChanged={onTasksChanged} />
      )}
      {initialTab === 'calendar' && (
        <CalendarPage
          eventsByDate={eventsByDate}
          googleCalendarEvents={googleCalendarEvents}
          importedIcsCalendars={importedIcsCalendars}
          setImportedIcsCalendars={setImportedIcsCalendars}
          importedIcsEvents={importedIcsEvents}
          setImportedIcsEvents={setImportedIcsEvents}
          onNavigate={onNavigate}
        />
      )}
      {initialTab === 'sources' && <SourcesPage onNavigate={onNavigate} />}
    </Suspense>
  )
}
