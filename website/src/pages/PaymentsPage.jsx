import '../styles/pages/payments.css'
import { useMemo, useState } from 'react'
import { CreditCard, Plus, Search } from 'lucide-react'
import {
  Alert, ConfirmDialog, EmptyState, FilterBar, FilterPills, LoadingState, MetricCard, MetricGrid, PageTemplate,
  SearchBar, UndoAction,
} from '../components/ui'
import { useRecordFromUrl } from '../hooks/useRecordFromUrl'
import { usePersistentState } from '../hooks/usePersistentState'
import { PAYMENTS_FILTER_KEY } from '../lib/storageKeys'
import { PaymentFormModal } from './payments/PaymentFormModal'
import { PaymentList } from './payments/PaymentList'
import { filterPayments, formatTotals, groupPayments, monthlyAmount } from './payments/paymentUtils'
import { usePayments } from './payments/usePayments'

const DEFAULT_CURRENCY = 'USD'

export function PaymentsPage() {
  const { payments, loading, error, setError, ...actions } = usePayments()
  const [kind, setKind] = usePersistentState(PAYMENTS_FILTER_KEY, 'all')
  const [searchQuery, setSearchQuery] = useState('')
  const [form, setForm] = useState(null)
  const [deleteRequest, setDeleteRequest] = useState(null)
  const [undo, setUndo] = useState(null)
  const [busyId, setBusyId] = useState(null)

  useRecordFromUrl(payments, setForm)

  const now = new Date()
  const visible = useMemo(() => filterPayments(payments, { kind, query: searchQuery }), [kind, payments, searchQuery])
  const groups = groupPayments(payments, now)
  const itemsOf = (groupId) => groups.find(({ id }) => id === groupId)?.items ?? []
  const overdue = itemsOf('overdue')
  const soon = itemsOf('soon')
  const repeating = payments.filter(({ repeats }) => repeats !== 'none')
  const isFiltered = Boolean(searchQuery || kind !== 'all')
  const countOf = (value) => payments.filter((payment) => payment.kind === value).length

  const resetFilters = () => {
    setSearchQuery('')
    setKind('all')
  }

  const pay = async (payment) => {
    setBusyId(payment.id)
    setError('')
    try {
      await actions.pay(payment.id)
      setUndo({ title: `Marked “${payment.title}” as paid`, run: () => actions.undoPay(payment) })
    } catch (failure) {
      setError(failure.message)
    } finally {
      setBusyId(null)
    }
  }

  const confirmDelete = async () => {
    const { id, title } = deleteRequest
    await actions.remove(id)
    setUndo({ title: `Removed “${title}”`, run: () => actions.restore(id) })
    setDeleteRequest(null)
  }

  const runUndo = async () => {
    await undo.run()
    setUndo((current) => (current === undo ? null : current))
  }

  const addButton = (
    <button className="primary-button" type="button" onClick={() => setForm({})}>
      <Plus size={15} aria-hidden="true" /> Add payment
    </button>
  )

  const renderBody = () => {
    if (loading) return <LoadingState label="Loading payments" skeleton variant="list" />
    if (visible.length) {
      return (
        <PaymentList
          groups={groupPayments(visible, now)}
          now={now}
          busyId={busyId}
          onPay={pay}
          onEdit={setForm}
          onDelete={setDeleteRequest}
        />
      )
    }
    if (isFiltered) {
      return (
        <EmptyState
          icon={Search}
          title="No payments match"
          description="Try a different search or filter."
          action={<button className="secondary-button" type="button" onClick={resetFilters}>Clear filters</button>}
        />
      )
    }
    // An empty list after a failed load says nothing about the user's payments
    if (error) return null
    return (
      <EmptyState
        icon={CreditCard}
        title="No payments yet"
        description="Add your subscriptions and bills to see when each one is due and get a reminder before."
        action={addButton}
      />
    )
  }

  return (
    <PageTemplate
      title="Payments"
      notices={(undo || error) && (
        <>
          {undo && <UndoAction key={undo.title} title={undo.title} onUndo={runUndo} onDismiss={() => setUndo(null)} />}
          {error && <Alert variant="error" onDismiss={() => setError('')}>{error}</Alert>}
        </>
      )}
      toolbar={
        <FilterBar
          search={
            <SearchBar value={searchQuery} onChange={setSearchQuery} placeholder="Search payments by name..." ariaLabel="Search payments" />
          }
          filters={
            <FilterPills
              ariaLabel="Filter payments"
              items={[
                { id: 'all', label: 'All', count: payments.length },
                { id: 'subscription', label: 'Subscriptions', count: countOf('subscription') },
                { id: 'payment', label: 'Bills', count: countOf('payment') },
              ]}
              activeId={kind}
              onChange={setKind}
            />
          }
          actions={addButton}
          isFiltered={isFiltered}
          onReset={resetFilters}
        />
      }
      metrics={payments.length > 0 && (
        <MetricGrid ariaLabel="Payment totals">
          <MetricCard className="compact" label="Overdue" value={overdue.length} detail={formatTotals(overdue)} />
          <MetricCard className="compact" label="Due within 7 days" value={soon.length} detail={formatTotals(soon)} />
          <MetricCard
            className="compact"
            label="Average per month"
            value={formatTotals(repeating, monthlyAmount) || '—'}
            detail={`${repeating.length} repeating`}
          />
        </MetricGrid>
      )}
      overlays={
        <>
          {form && (
            <PaymentFormModal
              key={form.id}
              payment={form}
              defaultCurrency={payments[0]?.currency ?? DEFAULT_CURRENCY}
              onSave={actions.save}
              onClose={() => setForm(null)}
            />
          )}
          <ConfirmDialog
            isOpen={Boolean(deleteRequest)}
            title="Delete payment?"
            message={`“${deleteRequest?.title}” and its reminder will be removed. This does not cancel the subscription itself. You can undo this after removal.`}
            confirmLabel="Delete payment"
            onCancel={() => setDeleteRequest(null)}
            onConfirm={confirmDelete}
          />
        </>
      }
    >
      {renderBody()}
    </PageTemplate>
  )
}
