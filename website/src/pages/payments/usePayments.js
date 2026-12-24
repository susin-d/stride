import { useCallback, useEffect, useState } from 'react'
import {
  deletePayment, loadPayments, markPaymentPaid, restorePayment, savePayment, undoPaymentPaid,
} from '../../lib/paymentsApi'

export function usePayments() {
  const [payments, setPayments] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    const refresh = async () => {
      try {
        const loaded = await loadPayments()
        if (!active) return
        setPayments(loaded)
        setError('')
      } catch (failure) {
        if (active) setError(failure.message)
      } finally {
        if (active) setLoading(false)
      }
    }
    void refresh()
    window.addEventListener('stride:sync-invalidate', refresh)
    return () => {
      active = false
      window.removeEventListener('stride:sync-invalidate', refresh)
    }
  }, [])

  const upsert = useCallback((saved) => {
    setPayments((current) =>
      current.some((item) => item.id === saved.id)
        ? current.map((item) => (item.id === saved.id ? saved : item))
        : [saved, ...current],
    )
  }, [])

  return {
    payments,
    loading,
    error,
    setError,
    save: async (values) => upsert(await savePayment(values)),
    pay: async (id) => upsert(await markPaymentPaid(id)),
    undoPay: async (previous) => upsert(await undoPaymentPaid(previous)),
    restore: async (id) => upsert(await restorePayment(id)),
    remove: async (id) => {
      await deletePayment(id)
      setPayments((current) => current.filter((item) => item.id !== id))
    },
  }
}
