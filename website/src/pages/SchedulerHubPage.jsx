import { lazy, Suspense, useEffect, useState } from 'react'
import { CalendarClock, CalendarDays, Workflow } from 'lucide-react'
import { LoadingState, TabNav } from '../components/ui'

const SchedulerPage = lazy(() => import('./SchedulerPage').then((m) => ({ default: m.SchedulerPage })))
const CalendarPage = lazy(() => import('./CalendarPage').then((m) => ({ default: m.CalendarPage })))
const SourcesPage = lazy(() => import('./SourcesPage').then((m) => ({ default: m.SourcesPage })))

const SCHEDULER_TABS = [
  { id: 'timetable', label: 'Timetable', icon: CalendarClock },
  { id: 'calendar', label: 'Calendar', icon: CalendarDays },
  { id: 'sources', label: 'Sources', icon: Workflow },
]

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
  const [activeTab, setActiveTab] = useState(initialTab)

  useEffect(() => {
    setActiveTab(initialTab)
  }, [initialTab])

  const handleTabChange = (tabId) => {
    setActiveTab(tabId)
    const targetPage = tabId === 'timetable' ? 'scheduler' : tabId
    onNavigate?.(targetPage)
  }

  return (
    <section className="hub-page">
      <TabNav
        tabs={SCHEDULER_TABS}
        activeTab={activeTab}
        onChange={handleTabChange}
        className="hub-page-tabs"
        ariaLabel="Scheduler sections"
      />
      <div className="hub-page-panel">
        <Suspense fallback={<LoadingState message="Loading section…" />}>
          {activeTab === 'timetable' && (
            <SchedulerPage key={userId} userId={userId} onTasksChanged={onTasksChanged} />
          )}
          {activeTab === 'calendar' && (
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
          {activeTab === 'sources' && <SourcesPage onNavigate={onNavigate} />}
        </Suspense>
      </div>
    </section>
  )
}
