import { daysUntil } from '../../dashboard/cardData'

export const KIND_OPTIONS = [
  { value: 'subscription', label: 'Subscription' },
  { value: 'payment', label: 'Payment or bill' },
]

export const REPEAT_OPTIONS = [
  { value: 'none', label: 'Does not repeat' },
  { value: 'weekly', label: 'Weekly' },
  { value: 'monthly', label: 'Monthly' },
  { value: 'quarterly', label: 'Every 3 months' },
  { value: 'yearly', label: 'Yearly' },
]

const NO_REMINDER = 'off'
const REMINDER_DAYS = [0, 1, 3, 7, 14, 30]
const COMMON_CURRENCIES = ['USD', 'EUR', 'GBP', 'INR', 'JPY', 'AUD', 'CAD', 'SGD', 'AED', 'CHF']
const DUE_SOON_DAYS = 7
const WEEKS_PER_MONTH = 52 / 12
const PER_MONTH = { weekly: WEEKS_PER_MONTH, monthly: 1, quarterly: 1 / 3, yearly: 1 / 12 }

const plural = (count) => `${count} ${count === 1 ? 'day' : 'days'}`

export const REMINDER_OPTIONS = [
  { value: NO_REMINDER, label: 'No reminder' },
  ...REMINDER_DAYS.map((days) => ({ value: String(days), label: days ? `${plural(days)} before` : 'On the day' })),
]

export const reminderToOption = (days) => (days == null ? NO_REMINDER : String(days))
export const optionToReminder = (value) => (value === NO_REMINDER ? null : Number(value))

/** Common currencies, plus the one that is in use. */
export function currencyOptions(current) {
  return [...new Set([current, ...COMMON_CURRENCIES])].map((code) => ({ value: code, label: code }))
}

/** A date such as 2026-12-31, as the start of that day here; `new Date(key)` would read it as UTC. */
const localDay = (dateKey) => new Date(`${dateKey}T00:00:00`)

export const daysLeft = (payment, now) => daysUntil(localDay(payment.dueDate), now)

export function describeDaysLeft(days) {
  if (days < 0) return `${plural(-days)} overdue`
  if (days === 0) return 'Due today'
  return days === 1 ? 'Due tomorrow' : `Due in ${plural(days)}`
}

export function formatDay(dateKey) {
  return localDay(dateKey).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' })
}

export function formatAmount(amount, currency) {
  return new Intl.NumberFormat(undefined, { style: 'currency', currency }).format(amount)
}

/** Paid | overdue | soon (within a week) | later. */
export function paymentStatus(payment, now) {
  if (payment.completed) return 'paid'
  const days = daysLeft(payment, now)
  if (days < 0) return 'overdue'
  return days <= DUE_SOON_DAYS ? 'soon' : 'later'
}

const GROUP_LABELS = { overdue: 'Overdue', soon: 'Due within 7 days', later: 'Later', paid: 'Paid' }

/** Payments by urgency, nearest deadline first. Empty groups are left out. */
export function groupPayments(payments, now) {
  const sorted = [...payments].sort((a, b) => a.dueDate.localeCompare(b.dueDate) || a.title.localeCompare(b.title))
  return Object.entries(GROUP_LABELS)
    .map(([id, label]) => ({ id, label, items: sorted.filter((payment) => paymentStatus(payment, now) === id) }))
    .filter(({ items }) => items.length > 0)
}

export function filterPayments(payments, { kind = 'all', query = '' }) {
  const needle = query.trim().toLowerCase()
  return payments.filter((payment) =>
    (kind === 'all' || payment.kind === kind) && payment.title.toLowerCase().includes(needle))
}

/** Total for each currency, such as "$20.00 + €5.00"; amounts in different currencies are never added up. */
export function formatTotals(payments, amountOf = ({ amount }) => amount) {
  const totals = new Map()
  for (const payment of payments) {
    if (payment.amount == null) continue
    totals.set(payment.currency, (totals.get(payment.currency) ?? 0) + amountOf(payment))
  }
  return [...totals].map(([currency, total]) => formatAmount(total, currency)).join(' + ')
}

/** What a repeating payment costs in an average month. */
export const monthlyAmount = ({ amount, repeats }) => amount * (PER_MONTH[repeats] ?? 0)
