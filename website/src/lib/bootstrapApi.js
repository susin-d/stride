import { apiRequest, readCachedResponse } from './request'
import { fetchCallApprovals } from './callsApi'
import { fetchWhatsAppApprovals } from './whatsappApi'

const BOOTSTRAP_PATH = '/bootstrap'

export function getCachedBootstrap() {
  return readCachedResponse(BOOTSTRAP_PATH)
}

export function fetchBootstrap({ force = false } = {}) {
  return apiRequest(BOOTSTRAP_PATH, {
    useCache: !force,
    persistCache: true,
    errorMessage: 'Could not load your session.',
    missingTokenMessage: 'Sign in to continue.',
  })
}

export async function fetchUnifiedApprovals() {
  try {
    return await apiRequest('/approvals', {
      useCache: false,
      errorMessage: 'Could not load items waiting for approval.',
    })
  } catch (error) {
    if (error?.status === 404) {
      const [whatsapp, calls] = await Promise.all([
        fetchWhatsAppApprovals().catch(() => []),
        fetchCallApprovals().catch(() => []),
      ])
      return { whatsapp, calls }
    }
    throw error
  }
}
