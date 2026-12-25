import { Alert, EmptyState, LoadingState } from '../components/ui'

const PAGE_RESOURCES = {
  dashboard: ['projects', 'jobs', 'todos', 'documents', 'hackathons', 'notifications', 'contests'],
  projects: ['projects'],
  'project-detail': ['projects'],
  jobs: ['jobs'],
  todo: ['todos'],
  documents: ['documents'],
  'document-opener': ['documents'],
  hackathons: ['hackathons'],
  'hackathon-detail': ['hackathons'],
  calendar: ['calendar', 'todos', 'projects', 'jobs', 'hackathons', 'contests', 'payments'],
  compete: ['contests'],
}

export function WorkspaceLoadState({ page, loads, onRetry, children }) {
  const keys = PAGE_RESOURCES[page]
  if (!keys) return children

  const resources = keys.map((key) => loads[key])
  const failures = resources.filter((resource) => resource?.error)
  const refreshed = resources.filter((resource) => resource?.refreshedAt)
  const isInitialLoading = !refreshed.length && resources.some((resource) => !resource)

  const retry = <button type="button" className="secondary-button" onClick={onRetry}>Retry</button>
  const offline = failures.some(({ error }) => error.category === 'offline')
  if (failures.length && !refreshed.length && !isInitialLoading) {
    return (
      <EmptyState
        title="Workspace records unavailable"
        description={offline ? 'Reconnect to load your workspace records.' : 'We could not load these records.'}
        action={retry}
      />
    )
  }

  return (
    <>
      {isInitialLoading && <LoadingState label="Loading workspace records" bar />}
      {failures.length > 0 && (
        <Alert variant="warning" title="Some workspace records could not be refreshed">
          {offline ? 'Reconnect to check for updates.' : 'Available records are shown below.'} {retry}
        </Alert>
      )}
      {children}
    </>
  )
}
