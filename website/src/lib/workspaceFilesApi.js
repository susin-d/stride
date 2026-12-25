import { fetchFileBlob, saveBlob } from './fileDownloads'
import { apiRequest } from './request'

const ERROR_MESSAGE = 'Workspace file operation failed.'
const TOKEN_MESSAGE = 'Sign in to access workspace files.'

function request(path = '', options = {}) {
  return apiRequest(`/workspace-files${path}`, {
    errorMessage: ERROR_MESSAGE,
    missingTokenMessage: TOKEN_MESSAGE,
    ...options,
  })
}

export async function listWorkspaces() {
  const data = await request('/workspaces')
  return data?.workspaces ?? []
}

export async function createWorkspace(name) {
  return request('/workspaces', {
    method: 'POST',
    body: JSON.stringify({ name }),
  })
}

export async function renameWorkspace(workspaceId, name) {
  return request(`/workspaces/${encodeURIComponent(workspaceId)}`, {
    method: 'PATCH',
    body: JSON.stringify({ name }),
  })
}

export async function deleteWorkspace(workspaceId) {
  return request(`/workspaces/${encodeURIComponent(workspaceId)}`, {
    method: 'DELETE',
  })
}

export async function loadFileTree(workspaceId = 'default', options = {}) {
  const query = workspaceId ? `?workspace_id=${encodeURIComponent(workspaceId)}` : ''
  const data = await request(`/tree${query}`, options)
  return data?.files ?? []
}

export async function readFile(filePath, workspaceId = 'default') {
  const query = workspaceId ? `?workspace_id=${encodeURIComponent(workspaceId)}` : ''
  return request(`/${filePath}${query}`)
}

export async function writeFile(filePath, content, encoding = 'utf-8', workspaceId = 'default') {
  const query = workspaceId ? `?workspace_id=${encodeURIComponent(workspaceId)}` : ''
  return request(`/${filePath}${query}`, {
    method: 'PUT',
    body: JSON.stringify({ content, encoding }),
  })
}

export async function deleteFile(filePath, workspaceId = 'default') {
  const query = workspaceId ? `?workspace_id=${encodeURIComponent(workspaceId)}` : ''
  return request(`/${filePath}${query}`, { method: 'DELETE' })
}

const ASSET_TYPES = {
  png: 'image/png',
  jpg: 'image/jpeg',
  jpeg: 'image/jpeg',
  webp: 'image/webp',
  gif: 'image/gif',
  svg: 'image/svg+xml',
  mp4: 'video/mp4',
  webm: 'video/webm',
  mp3: 'audio/mpeg',
  wav: 'audio/wav',
  ogg: 'audio/ogg',
  pdf: 'application/pdf',
  csv: 'text/csv',
  json: 'application/json',
  zip: 'application/zip',
}

/** A workspace file as a Blob (images, videos, audio, documents, charts, etc.). */
export function loadWorkspaceAsset(path, workspaceId = 'default', errorMessage = 'This file is not available.') {
  const query = new URLSearchParams({ path, workspace_id: workspaceId })
  const ext = path.split('.').pop()?.toLowerCase() ?? ''
  const type = ASSET_TYPES[ext]
  return fetchFileBlob(`/workspace-files/raw?${query}`, { type, errorMessage })
}

/** An image of the workspace as a Blob. */
export function loadWorkspaceImage(path, workspaceId = 'default') {
  return loadWorkspaceAsset(path, workspaceId, 'This image is not available.')
}

/** Download any workspace file directly to the user's computer. */
export async function downloadWorkspaceFile(path, workspaceId = 'default') {
  const blob = await loadWorkspaceAsset(path, workspaceId)
  const filename = path.split('/').pop() || 'download'
  saveBlob(blob, filename)
}
