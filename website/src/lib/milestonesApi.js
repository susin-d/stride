import { apiRequest } from './request'

const BASE_PATH = '/milestones'
const PAGE_SIZE = 50

function request(path = '', options = {}) {
  return apiRequest(path, {
    basePath: BASE_PATH,
    errorMessage: 'Milestones are unavailable right now.',
    missingTokenMessage: 'Sign in to access your milestones.',
    ...options,
  })
}

export function mapMilestoneFromApi(milestone) {
  return {
    id: milestone.id,
    title: milestone.title,
    dueDate: milestone.due_date ?? '',
    progressCurrent: milestone.progress_current ?? 0,
    progressTarget: milestone.progress_target ?? null,
    progressUnit: milestone.progress_unit ?? '',
  }
}

export async function loadMilestones() {
  const milestones = []
  let cursor = null
  do {
    const params = new URLSearchParams({ limit: String(PAGE_SIZE) })
    if (cursor) params.set('cursor', cursor)
    const page = await request(`?${params}`)
    milestones.push(...(page.items ?? []).map(mapMilestoneFromApi))
    cursor = page.has_more ? page.next_cursor : null
  } while (cursor)
  return milestones
}

/** Creates a milestone, or updates it when `id` is given. */
export async function saveMilestone({ id, title, dueDate, progressCurrent, progressTarget, progressUnit }) {
  const saved = await request(id ? `/${encodeURIComponent(id)}` : '', {
    method: id ? 'PATCH' : 'POST',
    invalidate: [BASE_PATH],
    body: JSON.stringify({
      title,
      due_date: dueDate || null,
      progress_current: progressCurrent,
      progress_target: progressTarget,
      progress_unit: progressUnit || null,
    }),
  })
  return mapMilestoneFromApi(saved)
}

export function deleteMilestone(milestoneId) {
  return request(`/${encodeURIComponent(milestoneId)}`, { method: 'DELETE', invalidate: [BASE_PATH] })
}

export async function restoreMilestone(milestoneId) {
  return mapMilestoneFromApi(
    await request(`/${encodeURIComponent(milestoneId)}/restore`, { method: 'POST', invalidate: [BASE_PATH] }),
  )
}
