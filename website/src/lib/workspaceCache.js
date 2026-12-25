import { invalidateRequestCache } from './request'

const WORKSPACE_PATHS = [
  '/contests', '/dashboard-overview', '/documents', '/hackathons', '/jobs', '/links', '/milestones',
  '/notifications', '/payments', '/projects', '/todos', '/workspace',
]

/** Forget loaded workspace records, so that a change made elsewhere shows on the next load. */
export function invalidateWorkspaceCache() {
  invalidateRequestCache((key) => WORKSPACE_PATHS.some((path) => key.includes(path)))
}
