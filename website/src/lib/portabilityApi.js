import { apiRequest } from './request'
import { invalidateWorkspaceCache } from './workspaceCache'

export function exportWorkspaceJson() {
  return apiRequest('/export', { useCache: false, errorMessage: 'Could not export workspace data.' })
}

export async function importWorkspaceJson(bundle) {
  const res = await apiRequest('/import', {
    method: 'POST',
    body: JSON.stringify(bundle),
    errorMessage: 'Could not import workspace data.',
  })
  invalidateWorkspaceCache()
  return res
}

export async function importTodosCsv(csvText) {
  const res = await apiRequest('/import/csv', {
    method: 'POST',
    body: JSON.stringify({ csv_text: csvText }),
    errorMessage: 'Could not import CSV tasks.',
  })
  invalidateWorkspaceCache()
  return res
}
