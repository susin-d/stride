/** Files from the API: loaded with the user's session, then shown or saved to the device. */
import { getStoredAuthToken } from './authStorage'
import { API_URL, fetchWithTimeout } from './request'

const FILE_TIMEOUT_MS = 60_000

export async function fetchFileBlob(path, { type, errorMessage = 'Could not load the file.' } = {}) {
  // Not apiRequest: the answer is a file, not JSON.
  const response = await fetchWithTimeout(
    `${API_URL}${path}`,
    { headers: { Authorization: `Bearer ${getStoredAuthToken()}` } },
    FILE_TIMEOUT_MS,
  )
  if (!response.ok) {
    const failure = await response.json().catch(() => null) // an error page of a proxy is not JSON
    throw new Error(typeof failure?.detail === 'string' ? failure.detail : errorMessage)
  }
  const blob = await response.blob()
  return type ? new Blob([blob], { type }) : blob
}

export function saveBlob(blob, filename) {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  // The browser has taken the file over once the click was handled
  window.setTimeout(() => URL.revokeObjectURL(url), FILE_TIMEOUT_MS)
}
