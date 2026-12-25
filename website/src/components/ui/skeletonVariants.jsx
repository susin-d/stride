/**
 * Structural page-matched skeleton layouts for LoadingState.
 */

const Bone = ({ className = '' }) => (
  <span className={`skel-bone ${className}`.trim()} aria-hidden="true" />
)

function SchedulerSkeleton() {
  return (
    <div className="skel-scheduler" aria-hidden="true">
      <div className="skel-sched-grid">
        <div className="skel-sched-head">
          <Bone className="skel-w-xs skel-h-xs" />
          <div className="skel-sched-days">
            {[0, 1, 2, 3, 4].map((d) => (
              <Bone key={d} className="skel-h-sm skel-w-md" />
            ))}
          </div>
        </div>
        <div className="skel-sched-body">
          {[0, 1, 2, 3, 4, 5, 6, 7].map((row) => (
            <div key={row} className="skel-sched-row">
              <Bone className="skel-w-xs skel-h-xs" />
              <div className="skel-sched-line" />
            </div>
          ))}
          <Bone className="skel-sched-block skel-sched-block--a" />
          <Bone className="skel-sched-block skel-sched-block--b" />
          <Bone className="skel-sched-block skel-sched-block--c" />
        </div>
      </div>
      <div className="skel-sched-rail">
        <div className="skel-sched-rail-tabs">
          <Bone className="skel-h-sm skel-w-md" />
          <Bone className="skel-h-sm skel-w-md" />
        </div>
        <div className="skel-sched-rail-body">
          <Bone className="skel-h-md skel-w-full" />
          <div className="skel-stack">
            {[0, 1, 2, 3].map((i) => (
              <div key={i} className="skel-row-compact">
                <Bone className="skel-check" />
                <div className="skel-row-lines">
                  <Bone className="skel-h-sm skel-w-lg" />
                  <Bone className="skel-h-xs skel-w-sm" />
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}

function CalendarSkeleton() {
  return (
    <div className="skel-calendar" aria-hidden="true">
      <div className="skel-bar">
        <Bone className="skel-h-md skel-w-md" />
        <Bone className="skel-h-md skel-w-sm" />
      </div>
      <div className="skel-cal-grid">
        {Array.from({ length: 21 }, (_, i) => (
          <div key={i} className="skel-cal-cell">
            <Bone className="skel-h-xs skel-w-xs" />
            {i % 4 === 1 && <Bone className="skel-h-sm skel-w-full" />}
            {i % 5 === 2 && <Bone className="skel-h-sm skel-w-lg" />}
          </div>
        ))}
      </div>
    </div>
  )
}

function DashboardSkeleton() {
  return (
    <div className="skel-dashboard" aria-hidden="true">
      <div className="skel-kpi-row">
        {[0, 1, 2, 3].map((i) => (
          <div key={i} className="skel-kpi-card">
            <Bone className="skel-h-xs skel-w-sm" />
            <Bone className="skel-h-xl skel-w-md" />
            <Bone className="skel-h-xs skel-w-lg" />
          </div>
        ))}
      </div>
      <div className="skel-bento-grid">
        <div className="skel-bento-card">
          <Bone className="skel-h-md skel-w-md" />
          <Bone className="skel-chart-area" />
        </div>
        <div className="skel-bento-card">
          <Bone className="skel-h-md skel-w-sm" />
          <div className="skel-stack">
            {[0, 1, 2, 3].map((i) => (
              <div key={i} className="skel-row-compact">
                <Bone className="skel-check" />
                <Bone className="skel-h-sm skel-w-full" />
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}

function CardsSkeleton() {
  return (
    <div className="skel-cards" aria-hidden="true">
      {[0, 1, 2, 3, 4, 5].map((i) => (
        <div key={i} className="skel-card">
          <div className="skel-card-head">
            <Bone className="skel-h-md skel-w-lg" />
            <Bone className="skel-pill" />
          </div>
          <Bone className="skel-h-xs skel-w-full" />
          <Bone className="skel-h-xs skel-w-md" />
          <div className="skel-card-foot">
            <Bone className="skel-h-xs skel-w-xs" />
            <Bone className="skel-h-xs skel-w-sm" />
          </div>
        </div>
      ))}
    </div>
  )
}

function ListSkeleton() {
  return (
    <div className="skel-list-wrap" aria-hidden="true">
      {[0, 1, 2, 3, 4, 5].map((i) => (
        <div key={i} className="skel-list-row">
          <Bone className="skel-check" />
          <div className="skel-row-lines">
            <Bone className="skel-h-sm skel-w-lg" />
            <Bone className="skel-h-xs skel-w-sm" />
          </div>
          <Bone className="skel-pill" />
        </div>
      ))}
    </div>
  )
}

function SplitSkeleton() {
  return (
    <div className="skel-split" aria-hidden="true">
      <div className="skel-split-list">
        {[0, 1, 2, 3, 4, 5].map((i) => (
          <div key={i} className="skel-chat-row">
            <Bone className="skel-avatar" />
            <div className="skel-row-lines">
              <Bone className="skel-h-sm skel-w-md" />
              <Bone className="skel-h-xs skel-w-full" />
            </div>
          </div>
        ))}
      </div>
      <div className="skel-split-detail">
        <div className="skel-detail-head">
          <Bone className="skel-h-lg skel-w-lg" />
          <Bone className="skel-h-xs skel-w-sm" />
        </div>
        <div className="skel-stack">
          <Bone className="skel-h-sm skel-w-full" />
          <Bone className="skel-h-sm skel-w-full" />
          <Bone className="skel-h-sm skel-w-lg" />
          <Bone className="skel-h-sm skel-w-md" />
        </div>
      </div>
    </div>
  )
}

function ChatListSkeleton() {
  return (
    <div className="skel-chat-list" aria-hidden="true">
      {[0, 1, 2, 3, 4].map((i) => (
        <div key={i} className="skel-chat-row">
          <Bone className="skel-avatar" />
          <div className="skel-row-lines">
            <Bone className="skel-h-sm skel-w-md" />
            <Bone className="skel-h-xs skel-w-lg" />
          </div>
        </div>
      ))}
    </div>
  )
}

function MetricsSkeleton() {
  return (
    <div className="skel-metrics" aria-hidden="true">
      <div className="skel-kpi-row">
        {[0, 1, 2, 3].map((i) => (
          <div key={i} className="skel-kpi-card">
            <Bone className="skel-h-xs skel-w-sm" />
            <Bone className="skel-h-xl skel-w-md" />
          </div>
        ))}
      </div>
      <div className="skel-bento-card">
        <Bone className="skel-h-md skel-w-md" />
        <Bone className="skel-chart-area" />
      </div>
    </div>
  )
}

function DetailSkeleton() {
  return (
    <div className="skel-detail" aria-hidden="true">
      <div className="skel-detail-head">
        <Bone className="skel-h-xl skel-w-md" />
        <Bone className="skel-h-xs skel-w-sm" />
      </div>
      <div className="skel-stack">
        <Bone className="skel-h-sm skel-w-full" />
        <Bone className="skel-h-sm skel-w-full" />
        <Bone className="skel-h-sm skel-w-lg" />
        <Bone className="skel-h-sm skel-w-full" />
        <Bone className="skel-h-sm skel-w-md" />
      </div>
    </div>
  )
}

export function SkeletonLayout({ variant = 'list' }) {
  switch (variant) {
    case 'scheduler':
      return <SchedulerSkeleton />
    case 'calendar':
      return <CalendarSkeleton />
    case 'dashboard':
      return <DashboardSkeleton />
    case 'cards':
      return <CardsSkeleton />
    case 'split':
      return <SplitSkeleton />
    case 'chat-list':
      return <ChatListSkeleton />
    case 'metrics':
      return <MetricsSkeleton />
    case 'detail':
      return <DetailSkeleton />
    case 'list':
    default:
      return <ListSkeleton />
  }
}
