import { lazy, Suspense } from 'react'
import { LoadingState } from '../components/ui'

const JobsPage = lazy(() => import('./JobsPage').then((m) => ({ default: m.JobsPage })))
const HackathonsPage = lazy(() => import('./HackathonsPage').then((m) => ({ default: m.HackathonsPage })))
const CompetePage = lazy(() => import('./CompetePage').then((m) => ({ default: m.CompetePage })))

export function OpportunitiesPage({
  initialTab = 'jobs',
  competeTab = 'contests',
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
    <section className="hub-page">
      <div className="hub-page-panel">
        <Suspense fallback={<LoadingState message="Loading section…" />}>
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
          {initialTab === 'compete' && (
            <CompetePage
              initialTab={competeTab}
              contestSites={contestSites}
              codingStats={codingStats}
              projects={projects}
              hackathons={hackathons}
              onNavigate={onNavigate}
            />
          )}
        </Suspense>
      </div>
    </section>
  )
}
