import { expect, it } from 'vitest'
import { formatMessage } from '../messages'

it('expands translated text without changing user data or message variables', () => {
  const template = 'Signed in as {email}'
  const email = 'test@example.com'
  expect(formatMessage(template, { email })).toBe(`Signed in as ${email}`)
  const expanded = formatMessage(template, { email }, true)
  expect(expanded).toContain(email)
  expect(expanded).toContain('Sïgnëd ïn ás')
  expect(expanded.length - `Signed in as ${email}`.length).toBe(5)
})
