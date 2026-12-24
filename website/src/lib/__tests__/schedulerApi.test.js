import { beforeEach, describe, expect, it, vi } from 'vitest'
import { apiRequest } from '../request'
import { saveTimezoneIfUnset } from '../schedulerApi'

vi.mock('../request', () => ({ apiRequest: vi.fn() }))

describe('saving the time zone', () => {
  beforeEach(() => apiRequest.mockReset())

  it('keeps the other preferences', async () => {
    apiRequest.mockResolvedValue({ timezone: null, workday_start: '08:00' })
    await saveTimezoneIfUnset('Asia/Kolkata')
    const [, options] = apiRequest.mock.calls[1]
    expect(options.method).toBe('PUT')
    expect(JSON.parse(options.body)).toEqual({ timezone: 'Asia/Kolkata', workday_start: '08:00' })
  })

  it('does not replace the zone the user chose', async () => {
    apiRequest.mockResolvedValue({ timezone: 'Europe/Berlin' })
    await saveTimezoneIfUnset('Asia/Kolkata')
    expect(apiRequest).toHaveBeenCalledTimes(1)
  })
})
