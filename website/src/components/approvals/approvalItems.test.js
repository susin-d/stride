import { expect, it } from 'vitest'
import { toApprovalItems } from './approvalItems'

const message = (values) => ({ id: 'm', chat_id: '15550000001@s.whatsapp.net', content: 'hi', created_at: '2026-01-02T10:00:00Z', ...values })
const target = (values) => toApprovalItems([message(values)], [])[0].target

it('always shows the number next to a contact’s name', () => {
  expect(target({ chat_name: 'Mum' })).toBe('Mum (+15550000001)')
  expect(target({ chat_name: null })).toBe('+15550000001')
  expect(target({ chat_name: '15550000001@s.whatsapp.net' })).toBe('+15550000001')
  expect(target({ chat_name: 'Family', chat_id: '120363@g.us' })).toBe('Family (group)')
  expect(target({ chat_name: null, chat_id: '99@lid' })).toBe('Unknown contact')
})

it('lists messages and calls together, oldest first', () => {
  const call = { id: 'c', phone_number: '+15550000002', message: 'Hello', from_eve: false, created_at: '2026-01-01T10:00:00Z' }
  const items = toApprovalItems([message()], [call])
  expect(items.map(({ kind, target: to, text }) => [kind, to, text])).toEqual([
    ['call', '+15550000002', 'Hello'],
    ['message', '+15550000001', 'hi'],
  ])
})
