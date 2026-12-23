import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { loadWhatsAppMedia, peekWhatsAppMedia } from '../whatsappMedia'

const fetchMock = vi.fn()

beforeEach(() => {
  fetchMock.mockReset()
  vi.stubGlobal('fetch', fetchMock)
  vi.stubGlobal('window', { setTimeout, clearTimeout })
  vi.stubGlobal('localStorage', { getItem: () => 'test-token', setItem: () => {} })
  let count = 0
  vi.spyOn(URL, 'createObjectURL').mockImplementation(() => `blob:${(count += 1)}`)
})

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

it('loads a file once, however often it is shown', async () => {
  fetchMock.mockImplementation(async () => new Response('file'))
  const urls = await Promise.all([loadWhatsAppMedia('chat', 'm1'), loadWhatsAppMedia('chat', 'm1')])
  expect(urls[0]).toBe(urls[1])
  expect(peekWhatsAppMedia('chat', 'm1')).toBe(urls[0])
  expect(fetchMock).toHaveBeenCalledTimes(1)
  expect(fetchMock.mock.calls[0][1].headers.Authorization).toBe('Bearer test-token')
})

it('can try again after a failure', async () => {
  fetchMock.mockResolvedValueOnce(new Response('', { status: 404 })).mockResolvedValueOnce(new Response('file'))
  await expect(loadWhatsAppMedia('chat', 'm2')).rejects.toThrow('not available')
  await expect(loadWhatsAppMedia('chat', 'm2')).resolves.toMatch(/^blob:/)
})
