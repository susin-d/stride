import { describe, expect, it } from 'vitest'
import {
  currencyOptions, describeDaysLeft, filterPayments, formatAmount, formatTotals, groupPayments, monthlyAmount,
  optionToReminder, paymentStatus, reminderToOption,
} from './paymentUtils'

const now = new Date(2026, 11, 25, 23, 30)
const payment = (id, dueDate, extra = {}) => ({
  id, title: id, kind: 'payment', amount: null, currency: 'USD', dueDate, repeats: 'none', completed: false, ...extra,
})

describe('payment helpers', () => {
  it('sorts payments into groups by local calendar day', () => {
    const groups = groupPayments([
      payment('far', '2027-01-02'), payment('edge', '2027-01-01'), payment('today', '2026-12-25'),
      payment('late', '2026-12-24'), payment('done', '2026-01-01', { completed: true }),
    ], now)
    expect(groups.map(({ id, items }) => [id, items.map((item) => item.id)])).toEqual([
      ['overdue', ['late']], ['soon', ['today', 'edge']], ['later', ['far']], ['paid', ['done']],
    ])
    expect(paymentStatus(payment('today', '2026-12-25'), now)).toBe('soon')
  })

  it('describes the time left', () => {
    expect([-2, -1, 0, 1, 5].map(describeDaysLeft)).toEqual([
      '2 days overdue', '1 day overdue', 'Due today', 'Due tomorrow', 'Due in 5 days',
    ])
  })

  it('filters by kind and text', () => {
    const list = [payment('Rent', '2026-12-31'), payment('Netflix', '2026-12-31', { kind: 'subscription' })]
    expect(filterPayments(list, { kind: 'subscription' }).map(({ id }) => id)).toEqual(['Netflix'])
    expect(filterPayments(list, { query: ' RENT ' }).map(({ id }) => id)).toEqual(['Rent'])
  })

  it('keeps currencies apart and spreads the cost over months', () => {
    const list = [
      payment('a', '2026-12-31', { amount: 120, repeats: 'yearly' }),
      payment('b', '2026-12-31', { amount: 5, repeats: 'monthly' }),
      payment('c', '2026-12-31', { amount: 9, currency: 'EUR', repeats: 'quarterly' }),
      payment('d', '2026-12-31', { repeats: 'monthly' }),
    ]
    expect(formatTotals(list, monthlyAmount)).toBe(`${formatAmount(15, 'USD')} + ${formatAmount(3, 'EUR')}`)
    expect(formatTotals([])).toBe('')
  })

  it('keeps reminder and currency values', () => {
    expect([null, 0, 7].map((days) => optionToReminder(reminderToOption(days)))).toEqual([null, 0, 7])
    expect(currencyOptions('SEK')[0].value).toBe('SEK')
    expect(currencyOptions('INR').filter(({ value }) => value === 'INR')).toHaveLength(1)
  })
})
