import { lazy, Suspense } from 'react'
import { LoadingState, skeletonForPage } from '../components/ui'

const JobsPage = lazy(() => import('./JobsPage').then((m) => ({ default: m.JobsPage })))
const HackathonsPage = lazy(() => import('./HackathonsPage').then((m) => ({ default: m.HackathonsPage })))
const CompetitiveCodingPage = lazy(() => import('./CompetitiveCodingPage').then((m) => ({ default: m.CompetitiveCodingPage })))
const StatsPage = lazy(() => import('./StatsPage').then((m) => ({ default: m.StatsPage })))

export function OpportunitiesPage({
  initialTab = 'jobs',
  jobs,
  setJobs,
  documents,
  creationIntent,
  jobsCanLoadMore,
  hackathonsCanLoadMore,
  loadingMore,
  onLoadMoreJobs,
  onLoadMoreHackathons,
  hackathons,
  setHackathons,
  onOpenHackathon,
  contestSites,
  codingStats,
  projects,
  onNavigate,
}) {
  return (
    <Suspense fallback={<LoadingState message="Loading section…" skeleton variant={skeletonForPage(initialTab)} />}>
      {initialTab === 'jobs' && (
        <JobsPage
          jobs={jobs}
          setJobs={setJobs}
          documents={documents}
          createIntent={creationIntent}
          canLoadMore={jobsCanLoadMore}
          loadingMore={loadingMore}
          onLoadMore={onLoadMoreJobs}
        />
      )}
      {initialTab === 'hackathons' && (
        <HackathonsPage
          hackathons={hackathons}
          setHackathons={setHackathons}
          canLoadMore={hackathonsCanLoadMore}
          loadingMore={loadingMore}
          onLoadMore={onLoadMoreHackathons}
          onOpenHackathon={onOpenHackathon}
        />
      )}
      {initialTab === 'compete' && <CompetitiveCodingPage contestSites={contestSites} />}
      {initialTab === 'stats' && (
        <StatsPage
          contestSites={contestSites}
          codingStats={codingStats}
          projects={projects}
          hackathons={hackathons}
          onNavigate={onNavigate}
        />
      )}
    </Suspense>
  )
}
