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

export function buildStudioProject(projectId) {
  return request(projectId, '/build', { method: 'POST' })
}

function resolveHostedUrl(rawUrl) {
  if (!rawUrl) return null
  if (/^https?:\/\//i.test(rawUrl)) return rawUrl
  return new URL(rawUrl, new URL(API_URL, window.location.origin)).href
}

function normalizePublishResponse(data) {
  return {
    ...data,
    url: resolveHostedUrl(data?.url),
    subdomainUrl: data?.subdomain_url || null,
    fallbackUrl: resolveHostedUrl(data?.fallback_url),
    publishDomain: data?.publish_domain || '',
    suggestedSlug: data?.suggested_slug || '',
    publishedAt: data?.published_at || null,
  }
}

export async function getPublishStatus(projectId) {
  const data = await request(projectId, '/publish')
  return normalizePublishResponse(data)
}

export async function publishStudioProject(projectId, slug) {
  const data = await request(projectId, '/publish', {
    method: 'POST',
    body: JSON.stringify({ slug: slug || null }),
  })
  return normalizePublishResponse(data)
}

export function unpublishStudioProject(projectId) {
  return request(projectId, '/publish', { method: 'DELETE' })
}

export async function downloadStudioProject({ id, name }) {
  const blob = await fetchFileBlob(`${BASE_PATH}/${encodeURIComponent(id)}/archive`)
  saveBlob(blob, `${name.replace(/[\\/:*?"<>|]+/g, ' ').trim() || 'project'}.zip`)
}
