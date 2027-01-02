import { OFFLINE_QUEUE_KEY } from './storageKeys'

const MAX_QUEUE_LENGTH = 100

function emitChange(queue) {
  if (typeof window !== 'undefined') {
    window.dispatchEvent(
      new CustomEvent('stride:offline-queue-change', { detail: { count: queue.length } }),
    )
  }
}

export function getOfflineQueue() {
  try {
    const raw = localStorage.getItem(OFFLINE_QUEUE_KEY)
    const parsed = raw ? JSON.parse(raw) : []
    return Array.isArray(parsed) ? parsed : []
  } catch {
    return []
  }
}

function saveQueue(queue) {
  try {
    localStorage.setItem(OFFLINE_QUEUE_KEY, JSON.stringify(queue.slice(-MAX_QUEUE_LENGTH)))
  } catch {
    /* storage quota exceeded */
  }
  emitChange(queue)
}

export function enqueueOfflineMutation(mutation) {
  const queue = getOfflineQueue()
  const entry = {
    id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
    queuedAt: new Date().toISOString(),
    ...mutation,
  }
  const next = [...queue, entry]
  saveQueue(next)
  return entry
}

export function clearOfflineQueue() {
  saveQueue([])
}

export async function flushOfflineQueue(executor) {
  const queue = getOfflineQueue()
  if (!queue.length) return { flushed: 0, remaining: 0 }
  if (typeof navigator !== 'undefined' && navigator.onLine === false) {
    return { flushed: 0, remaining: queue.length }
  }

  let flushed = 0
  const remaining = []
  for (let i = 0; i < queue.length; i += 1) {
    const item = queue[i]
    try {
      await executor(item)
      flushed += 1
    } catch (error) {
      // Stop on network failure; drop non-retryable 4xx client errors
      const status = error?.status ?? 0
      if (status >= 400 && status < 500) {
        continue
      }
      remaining.push(...queue.slice(i))
      break
    }
  }
  saveQueue(remaining)
  return { flushed, remaining: remaining.length }
}

export function installOfflineQueueListener(executor) {
  if (typeof window === 'undefined') return () => {}
  const onOnline = () => {
    flushOfflineQueue(executor).catch(() => {})
  }
  window.addEventListener('online', onOnline)
  return () => window.removeEventListener('online', onOnline)
}
