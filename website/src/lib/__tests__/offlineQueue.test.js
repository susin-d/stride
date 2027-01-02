import { beforeEach, describe, expect, it, vi } from 'vitest'
import {
  clearOfflineQueue,
  enqueueOfflineMutation,
  flushOfflineQueue,
  getOfflineQueue,
} from '../offlineQueue'

function createMemoryStorage() {
  const store = new Map()
  return {
    getItem: (key) => (store.has(key) ? store.get(key) : null),
    setItem: (key, val) => store.set(key, String(val)),
    removeItem: (key) => store.delete(key),
    clear: () => store.clear(),
  }
}

describe('offlineQueue', () => {
  beforeEach(() => {
    vi.stubGlobal('localStorage', createMemoryStorage())
    clearOfflineQueue()
  })

  it('enqueues and flushes mutations in FIFO order', async () => {
    enqueueOfflineMutation({ path: '/todos/1', method: 'PATCH', body: '{"completed":true}' })
    enqueueOfflineMutation({ path: '/todos/2', method: 'PATCH', body: '{"completed":false}' })
    expect(getOfflineQueue()).toHaveLength(2)

    const seen = []
    const result = await flushOfflineQueue(async (item) => {
      seen.push(item.path)
    })
    expect(result).toEqual({ flushed: 2, remaining: 0 })
    expect(seen).toEqual(['/todos/1', '/todos/2'])
    expect(getOfflineQueue()).toHaveLength(0)
  })

  it('keeps remaining items when a network error occurs mid-flush', async () => {
    enqueueOfflineMutation({ path: '/a', method: 'POST' })
    enqueueOfflineMutation({ path: '/b', method: 'POST' })

    const exec = vi.fn()
      .mockResolvedValueOnce(undefined)
      .mockRejectedValueOnce(new Error('Network down'))

    const result = await flushOfflineQueue(exec)
    expect(result).toEqual({ flushed: 1, remaining: 1 })
    expect(getOfflineQueue().map((x) => x.path)).toEqual(['/b'])
  })
})
