/** Websites and apps that Eve builds: plan, preview and download. */
import { fetchFileBlob, saveBlob } from './fileDownloads'
import { API_URL, apiRequest } from './request'

const BASE_PATH = '/studio/projects'

function request(projectId, path = '', options = {}) {
  return apiRequest(`/${encodeURIComponent(projectId)}${path}`, {
    basePath: BASE_PATH,
    errorMessage: 'This project is unavailable right now.',
    missingTokenMessage: 'Sign in to open your projects.',
    useCache: false, // Eve changes it while it is open
    ...options,
  })
}

export function getStudioProject(projectId) {
  return request(projectId)
}

/** `status` is "approved" or "rejected". */
export function setPlanStatus(projectId, status) {
  return request(projectId, '/plan/status', { method: 'POST', body: JSON.stringify({ status }) })
}

export async function openStudioPreview(projectId) {
  const preview = await request(projectId, '/preview', { method: 'POST' })
  return {
    url: new URL(preview.preview_url, new URL(API_URL, window.location.origin)).href,
    needsBuild: preview.needs_build,
    canBuild: preview.can_build,
  }
}

export function runStudioCommand(projectId, command, timeoutSeconds = 300) {
  return request(projectId, '/commands', {
    method: 'POST',
    body: JSON.stringify({ command, timeout_seconds: timeoutSeconds }),
  })
}

export async function downloadStudioProject({ id, name }) {
  const blob = await fetchFileBlob(`${BASE_PATH}/${encodeURIComponent(id)}/archive`)
  saveBlob(blob, `${name.replace(/[\\/:*?"<>|]+/g, ' ').trim() || 'project'}.zip`)
}
