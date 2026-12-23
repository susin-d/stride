import { lazy, Suspense, useEffect, useState } from 'react'
import { BriefcaseBusiness, Rocket, Trophy } from 'lucide-react'
import { LoadingState, TabNav } from '../components/ui'

const JobsPage = lazy(() => import('./JobsPage').then((m) => ({ default: m.JobsPage })))
const HackathonsPage = lazy(() => import('./HackathonsPage').then((m) => ({ default: m.HackathonsPage })))
const CompetePage = lazy(() => import('./CompetePage').then((m) => ({ default: m.CompetePage })))

const OPPORTUNITY_TABS = [
  { id: 'jobs', label: 'Jobs', icon: BriefcaseBusiness },
  { id: 'hackathons', label: 'Hackathons', icon: Rocket },
  { id: 'compete', label: 'Contests', icon: Trophy },
]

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
  const [activeTab, setActiveTab] = useState(initialTab)

  useEffect(() => {
    setActiveTab(initialTab)
  }, [initialTab])

  const handleTabChange = (tabId) => {
    setActiveTab(tabId)
    onNavigate?.(tabId)
  }

  return (
    <section className="hub-page">
      <TabNav
        tabs={OPPORTUNITY_TABS}
        activeTab={activeTab}
        onChange={handleTabChange}
        className="hub-page-tabs"
        ariaLabel="Opportunities sections"
      />
      <div className="hub-page-panel">
        <Suspense fallback={<LoadingState message="Loading section…" />}>
          {activeTab === 'jobs' && (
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
          {activeTab === 'hackathons' && (
            <HackathonsPage
              hackathons={hackathons}
              setHackathons={setHackathons}
              canLoadMore={hackathonsCanLoadMore}
              loadingMore={loadingMore}
              onLoadMore={onLoadMoreHackathons}
              onOpenHackathon={onOpenHackathon}
            />
          )}
          {activeTab === 'compete' && (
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
