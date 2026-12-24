import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { apiRequest } from '../../lib/request'
import { updateHackathon } from '../../lib/workspaceApi/hackathons'
import { timezoneOptions, toLocalInput } from '../timezones'

vi.mock('../../lib/request', async (original) => ({ ...(await original()), apiRequest: vi.fn() }))

it('offers UTC and the saved zone even under an older name', () => {
  const names = timezoneOptions('Asia/Calcutta')
  expect(names).toEqual(expect.arrayContaining(['UTC', 'Asia/Calcutta', 'Europe/Berlin']))
  expect(new Set(names).size).toBe(names.length)
})

describe.each([
  ['Asia/Kolkata', '2026-12-26T01:30'],
  ['America/New_York', '2026-12-25T15:00'],
])('date and time fields in %s', (zone, shown) => {
  const saved = '2026-12-25T20:00:00.000Z'

  beforeEach(() => vi.stubEnv('TZ', zone))
  afterEach(() => vi.unstubAllEnvs())

  it('shows local time', () => {
    expect(toLocalInput(saved)).toBe(shown)
  })

  it('saves an unchanged hackathon at the same time', async () => {
    apiRequest.mockResolvedValue({})
    await updateHackathon('h1', { startsAt: toLocalInput(saved), endsAt: toLocalInput(saved) })
    const [, options] = apiRequest.mock.lastCall
    expect(JSON.parse(options.body)).toEqual({ starts_at: saved, ends_at: saved })
  })
})

it('leaves a missing or unreadable time empty', () => {
  expect([toLocalInput(null), toLocalInput('soon')]).toEqual(['', ''])
})
