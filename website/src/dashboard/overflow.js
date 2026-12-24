const positive = (number) => Math.max(0, number || 0)

const countWhere = (items, matches) => items.filter(matches).length

/** How many records exist beyond the loaded ones: a total is the live list plus its overflow. */
export const NO_OVERFLOW = {
  completedTasks: 0,
  projects: 0,
  jobsByStatus: {},
  hackathons: 0,
  contests: 0,
  unreadNotifications: 0,
}

export function overviewOverflow(overview, enabledPlatforms) {
  const { totals } = overview
  if (!totals) return NO_OVERFLOW
  const itemsOf = (name) => overview[name]?.items ?? []

  const jobsByStatus = {}
  for (const [status, total] of Object.entries(totals.jobs_by_status ?? {})) {
    const missing = total - countWhere(itemsOf('jobs'), (job) => job.status === status)
    if (missing > 0) jobsByStatus[status] = missing
  }
  const isEnabled = (platform) => enabledPlatforms.includes(platform)
  const contestTotal = Object.entries(totals.contests_by_platform ?? {})
    .reduce((sum, [platform, total]) => sum + (isEnabled(platform) ? total : 0), 0)

  return {
    completedTasks: positive(totals.completed_todos - countWhere(itemsOf('todos'), (task) => task.completed)),
    projects: positive(totals.projects - itemsOf('projects').length),
    jobsByStatus,
    hackathons: positive(totals.hackathons - itemsOf('hackathons').length),
    contests: positive(contestTotal - countWhere(itemsOf('contests'), (contest) => isEnabled(contest.platformId))),
    unreadNotifications: positive(
      totals.unread_notifications - countWhere(itemsOf('notifications'), (notification) => notification.unread),
    ),
  }
}

/** Repositories on GitHub that were not loaded; ``repositoryCount`` is their total. */
export function unloadedRepositories(projects, repositoryCount) {
  return positive(repositoryCount - countWhere(projects, (project) => project.source === 'github'))
}
