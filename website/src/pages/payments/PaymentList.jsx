import { Bell, CalendarDays, Check, Pencil, Repeat, Trash2 } from 'lucide-react'
import { Badge } from '../../components/ui'
import { daysLeft, describeDaysLeft, formatAmount, formatDay, paymentStatus, REMINDER_OPTIONS, REPEAT_OPTIONS, reminderToOption } from './paymentUtils'

const STATUS_BADGES = { overdue: 'danger', soon: 'warning', later: 'default', paid: 'success' }
const labelOf = (options, value) => options.find((option) => option.value === value)?.label

function PaymentRow({ payment, now, busy, onPay, onEdit, onDelete }) {
  const { title, amount, currency, dueDate, repeats, autoPay, reminderDays, lastPaidOn, completed } = payment
  return (
    <li className="payment-item" data-record-id={payment.id}>
      <div className="payment-copy">
        <strong>{title}</strong>
        <div className="payment-meta">
          <span><CalendarDays size={12} aria-hidden="true" />{autoPay ? 'Renews' : 'Due'} {formatDay(dueDate)}</span>
          {repeats !== 'none' && (
            <span><Repeat size={12} aria-hidden="true" />{labelOf(REPEAT_OPTIONS, repeats)}{autoPay && ' · automatic'}</span>
          )}
          {!completed && reminderDays != null && (
            <span>
              <Bell size={12} aria-hidden="true" />
              Reminder {(labelOf(REMINDER_OPTIONS, reminderToOption(reminderDays)) ?? `${reminderDays} days before`).toLowerCase()}
            </span>
          )}
          {lastPaidOn && <span><Check size={12} aria-hidden="true" />Paid {formatDay(lastPaidOn)}</span>}
        </div>
      </div>
      <div className="payment-due">
        {amount != null && <strong>{formatAmount(amount, currency)}</strong>}
        <Badge variant={STATUS_BADGES[paymentStatus(payment, now)]}>
          {completed ? 'Paid' : describeDaysLeft(daysLeft(payment, now))}
        </Badge>
      </div>
      <div className="payment-actions">
        {!completed && (
          <button className="secondary-button" type="button" onClick={() => onPay(payment)} disabled={busy} aria-label={`Mark ${title} as paid`}>
            <Check size={14} aria-hidden="true" /> Mark paid
          </button>
        )}
        <button className="icon-button" type="button" onClick={() => onEdit(payment)} aria-label={`Edit ${title}`}>
          <Pencil size={15} />
        </button>
        <button className="icon-button" type="button" onClick={() => onDelete(payment)} aria-label={`Delete ${title}`}>
          <Trash2 size={15} />
        </button>
      </div>
    </li>
  )
}

export function PaymentList({ groups, busyId, ...rowProps }) {
  return groups.map(({ id, label, items }) => (
    <section className="payment-group" key={id} aria-labelledby={`payment-group-${id}`}>
      <h2 id={`payment-group-${id}`}>{label} <span>{items.length}</span></h2>
      <ul className="payment-list">
        {items.map((payment) => (
          <PaymentRow key={payment.id} payment={payment} busy={busyId === payment.id} {...rowProps} />
        ))}
      </ul>
    </section>
  ))
}
