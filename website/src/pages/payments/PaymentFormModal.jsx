import { useState } from 'react'
import { LinkedRecords } from '../../components/links/LinkedRecords'
import { Alert, CustomDropdown, Modal, ModalActions } from '../../components/ui'
import {
  currencyOptions, KIND_OPTIONS, optionToReminder, REMINDER_OPTIONS, reminderToOption, REPEAT_OPTIONS,
} from './paymentUtils'

const NEW_PAYMENT = {
  title: '', kind: 'subscription', amount: null, dueDate: '', repeats: 'monthly', autoPay: true, reminderDays: 3,
}

/** Create or edit a payment. Mount it only while open. */
export function PaymentFormModal({ payment, defaultCurrency, onSave, onClose }) {
  const isEditing = Boolean(payment.id)
  const [values, setValues] = useState({ ...NEW_PAYMENT, currency: defaultCurrency, ...payment })
  const [amount, setAmount] = useState(String(payment.amount ?? ''))
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const set = (name) => (value) => setValues((current) => ({ ...current, [name]: value }))
  const repeating = values.repeats !== 'none'

  const submit = async (event) => {
    event.preventDefault()
    const title = values.title.trim()
    if (!title) return
    setSaving(true)
    setError('')
    try {
      await onSave({
        ...values,
        title,
        amount: amount === '' ? null : Number(amount),
        autoPay: repeating && values.autoPay,
      })
      onClose()
    } catch (failure) {
      setError(failure.message)
      setSaving(false)
    }
  }

  return (
    <Modal
      isOpen
      onClose={onClose}
      className="todo-modal"
      subtitle={isEditing ? 'Edit payment' : 'New payment'}
      title={isEditing ? 'Update payment' : 'What do you need to pay?'}
    >
      <form className="payment-form" onSubmit={submit} aria-busy={saving}>
        <label htmlFor="payment-title">Name</label>
        <input
          id="payment-title"
          value={values.title}
          onChange={(event) => set('title')(event.target.value)}
          placeholder="e.g. Netflix, rent, credit card"
          maxLength={200}
          data-modal-initial-focus
          disabled={saving}
          required
        />
        <div className="payment-form-grid">
          <div>
            <label htmlFor="payment-kind">Type</label>
            <CustomDropdown id="payment-kind" value={values.kind} onChange={set('kind')} options={KIND_OPTIONS} disabled={saving} />
          </div>
          <div>
            <label htmlFor="payment-due">{repeating ? 'Next deadline' : 'Deadline'}</label>
            <input
              id="payment-due"
              type="date"
              min="2000-01-01"
              max="2100-12-31"
              value={values.dueDate}
              onChange={(event) => set('dueDate')(event.target.value)}
              disabled={saving}
              required
            />
          </div>
          <div>
            <label htmlFor="payment-amount">Amount (optional)</label>
            <input
              id="payment-amount"
              type="number"
              min="0"
              max="1000000000"
              step="0.01"
              value={amount}
              onChange={(event) => setAmount(event.target.value)}
              disabled={saving}
            />
          </div>
          <div>
            <label htmlFor="payment-currency">Currency</label>
            <CustomDropdown
              id="payment-currency"
              value={values.currency}
              onChange={set('currency')}
              options={currencyOptions(values.currency)}
              disabled={saving}
            />
          </div>
          <div>
            <label htmlFor="payment-repeats">Repeats</label>
            <CustomDropdown id="payment-repeats" value={values.repeats} onChange={set('repeats')} options={REPEAT_OPTIONS} disabled={saving} />
          </div>
          <div>
            <label htmlFor="payment-reminder">Reminder</label>
            <CustomDropdown
              id="payment-reminder"
              value={reminderToOption(values.reminderDays)}
              onChange={(value) => set('reminderDays')(optionToReminder(value))}
              options={REMINDER_OPTIONS}
              disabled={saving}
            />
          </div>
        </div>
        {repeating && (
          <label className="payment-form-check">
            <input
              type="checkbox"
              checked={values.autoPay}
              onChange={(event) => set('autoPay')(event.target.checked)}
              disabled={saving}
            />
            <span>Paid automatically<small>Moves to the next date by itself instead of becoming overdue.</small></span>
          </label>
        )}
        {error && <Alert variant="error" onDismiss={() => setError('')}>{error}</Alert>}
        <ModalActions>
          <button className="secondary-button" type="button" onClick={onClose} disabled={saving}>Cancel</button>
          <button className="primary-button" type="submit" disabled={saving}>
            {saving ? 'Saving…' : isEditing ? 'Save changes' : 'Add payment'}
          </button>
        </ModalActions>
      </form>
      {isEditing && <LinkedRecords kind="payments" recordId={payment.id} />}
    </Modal>
  )
}
