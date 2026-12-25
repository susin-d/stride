import { apiRequest } from './request'

const BASE_PATH = '/payments'
const PAGE_SIZE = 50

function request(path = '', options = {}) {
  return apiRequest(path, {
    basePath: BASE_PATH,
    errorMessage: 'Payments are unavailable right now.',
    missingTokenMessage: 'Sign in to access your payments.',
    ...options,
  })
}

function change(path, method, body) {
  return request(path, { method, invalidate: [BASE_PATH], ...(body && { body: JSON.stringify(body) }) })
}

export function mapPaymentFromApi(payment) {
  return {
    id: payment.id,
    title: payment.title,
    kind: payment.kind,
    amount: payment.amount ?? null,
    currency: payment.currency,
    dueDate: payment.due_date,
    repeats: payment.repeats,
    billingDay: payment.billing_day,
    autoPay: payment.auto_pay,
    reminderDays: payment.reminder_days ?? null,
    lastPaidOn: payment.last_paid_on ?? null,
    completed: payment.completed,
  }
}

export async function loadPayments() {
  const payments = []
  let cursor = null
  do {
    const params = new URLSearchParams({ limit: String(PAGE_SIZE) })
    if (cursor) params.set('cursor', cursor)
    const page = await request(`?${params}`)
    payments.push(...(page.items ?? []).map(mapPaymentFromApi))
    cursor = page.has_more ? page.next_cursor : null
  } while (cursor)
  return payments
}

/** Creates a payment, or updates it when `id` is given. */
export async function savePayment({ id, title, kind, amount, currency, dueDate, repeats, autoPay, reminderDays }) {
  return mapPaymentFromApi(await change(id ? `/${encodeURIComponent(id)}` : '', id ? 'PATCH' : 'POST', {
    title,
    kind,
    amount,
    currency,
    due_date: dueDate,
    repeats,
    auto_pay: autoPay,
    reminder_days: reminderDays,
  }))
}

/** Repeating payments move on to their next deadline; one-time payments are finished. */
export async function markPaymentPaid(paymentId) {
  return mapPaymentFromApi(await change(`/${encodeURIComponent(paymentId)}/pay`, 'POST'))
}

/** Takes back markPaymentPaid; `payment` is the record from before it. */
export async function undoPaymentPaid(payment) {
  return mapPaymentFromApi(await change(`/${encodeURIComponent(payment.id)}`, 'PATCH', {
    due_date: payment.dueDate,
    billing_day: payment.billingDay,
    last_paid_on: payment.lastPaidOn,
    completed: payment.completed,
  }))
}

export function deletePayment(paymentId) {
  return change(`/${encodeURIComponent(paymentId)}`, 'DELETE')
}

export async function restorePayment(paymentId) {
  return mapPaymentFromApi(await change(`/${encodeURIComponent(paymentId)}/restore`, 'POST'))
}
