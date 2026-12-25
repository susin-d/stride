/** Documents and presentations made by Eve. */
import { fetchFileBlob, saveBlob } from './fileDownloads'
import { apiRequest } from './request'

const BASE_PATH = '/eve/artifacts'

function request(path = '', options = {}) {
  return apiRequest(path, {
    basePath: BASE_PATH,
    errorMessage: 'This document is unavailable right now.',
    missingTokenMessage: 'Sign in to open your documents.',
    useCache: false, // Eve changes them while they are open
    ...options,
  })
}

const pathOf = (id) => `/${encodeURIComponent(id)}`

export function listArtifacts(cursor = null) {
  return request(cursor ? `?cursor=${encodeURIComponent(cursor)}` : '')
}

export function getArtifact(id) {
  return request(pathOf(id))
}

export function updateArtifact(id, { title, content, baseVersion }) {
  return request(pathOf(id), { method: 'PATCH', body: JSON.stringify({ title, content, base_version: baseVersion }) })
}

export function restoreArtifactVersion(id, version) {
  return request(`${pathOf(id)}/restore`, { method: 'POST', body: JSON.stringify({ version }) })
}

export function deleteArtifact(id) {
  return request(pathOf(id), { method: 'DELETE' })
}

export async function downloadArtifact({ id, title }, format) {
  const blob = await fetchFileBlob(`${BASE_PATH}${pathOf(id)}/download?format=${format}`)
  saveBlob(blob, `${title.replace(/[\\/:*?"<>|]+/g, ' ').trim() || 'document'}.${format}`)
}
