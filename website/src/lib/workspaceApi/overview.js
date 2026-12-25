import { request } from './_shared'

const DASHBOARD_PAGE_SIZE = 20 // as many as the other pages load, and the most the server allows

export function loadDashboardOverview(limit = DASHBOARD_PAGE_SIZE) {
  const safeLimit = Math.max(1, Math.min(limit, DASHBOARD_PAGE_SIZE))
  return request(`/dashboard-overview?limit=${safeLimit}`, { useCache: true, persistCache: true })
}
