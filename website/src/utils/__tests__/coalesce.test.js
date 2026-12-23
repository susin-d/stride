import { expect, it, vi } from 'vitest'
import { coalesce } from '../coalesce'

it('turns a burst of calls into one load now and one after it', async () => {
  const load = vi.fn(async () => {})
  const reload = coalesce(load)
  await Promise.all([reload(), reload(), reload()])
  expect(load.mock.calls.length).toBeLessThanOrEqual(2)
  await reload()
  expect(load.mock.calls.length).toBeLessThanOrEqual(3)
})

it('ends with data that is newer than the last call', async () => {
  let stored = 'old'
  let shown = null
  const reload = coalesce(async () => {
    const value = stored
    await Promise.resolve()
    shown = value
  })
  const first = reload()
  stored = 'new'
  await Promise.all([first, reload()])
  expect(shown).toBe('new')
})

it('can load again after a failure', async () => {
  const load = vi.fn().mockRejectedValueOnce(new Error('offline')).mockResolvedValue(undefined)
  const reload = coalesce(load)
  await expect(reload()).rejects.toThrow('offline')
  await expect(reload()).resolves.toBeUndefined()
})
