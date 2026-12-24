import { expect, it } from 'vitest'
import { timezoneOptions } from '../timezones'

it('offers UTC and the saved zone even under an older name', () => {
  const names = timezoneOptions('Asia/Calcutta')
  expect(names).toEqual(expect.arrayContaining(['UTC', 'Asia/Calcutta', 'Europe/Berlin']))
  expect(new Set(names).size).toBe(names.length)
})
