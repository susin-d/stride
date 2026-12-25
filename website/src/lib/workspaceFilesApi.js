import { fetchFileBlob } from './fileDownloads'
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

const IMAGE_TYPES = { png: 'image/png', jpg: 'image/jpeg', jpeg: 'image/jpeg', webp: 'image/webp', gif: 'image/gif' }

/** An image of the workspace as a Blob. */
export function loadWorkspaceImage(path, workspaceId = 'default') {
  const query = new URLSearchParams({ path, workspace_id: workspaceId })
  const type = IMAGE_TYPES[path.split('.').pop().toLowerCase()]
  return fetchFileBlob(`/workspace-files/raw?${query}`, { type, errorMessage: 'This image is not available.' })
}
