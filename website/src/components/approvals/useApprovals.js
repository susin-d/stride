/** Approvals hook — single responsibility: what Eve may only send or dial once the user approves it. */
import { useCallback, useEffect, useMemo, useState } from 'react'
import { approveWhatsAppMessage, discardWhatsAppApproval, fetchWhatsAppApprovals, whatsappSocket } from '../../lib'
import { approveCall, discardCallApproval, fetchCallApprovals } from '../../lib/callsApi'
import { coalesce } from '../../utils/coalesce'
import { APPROVALS_EVENT } from '../../utils/eveActions'
import { toApprovalItems } from './approvalItems'

const REFRESH_EVENTS = ['approvals_changed', 'reconnected']
const ACTIONS = {
  message: { approve: approveWhatsAppMessage, discard: discardWhatsAppApproval },
  call: { approve: approveCall, discard: discardCallApproval },
}

export function useApprovals() {
  const [messages, setMessages] = useState([])
  const [calls, setCalls] = useState([])

  const refresh = useMemo(() => {
    const load = async (fetchWaiting, show) => {
      try {
        show(await fetchWaiting())
      } catch (error) {
        console.error('Could not load what is waiting for approval:', error)
      }
    }
    return coalesce(() => Promise.all([load(fetchWhatsAppApprovals, setMessages), load(fetchCallApprovals, setCalls)]))
  }, [])

  useEffect(() => {
    const refreshWhenVisible = () => {
      if (!document.hidden) refresh()
    }
    refresh()
    window.addEventListener(APPROVALS_EVENT, refresh)
    document.addEventListener('visibilitychange', refreshWhenVisible)
    const unsubscribe = whatsappSocket.subscribe((event) => {
      if (REFRESH_EVENTS.includes(event?.type)) refresh()
    })
    return () => {
      window.removeEventListener(APPROVALS_EVENT, refresh)
      document.removeEventListener('visibilitychange', refreshWhenVisible)
      unsubscribe()
    }
  }, [refresh])

  /** `decision` is `approve` or `discard`. Returns the message or call that was made, if any. */
  const decide = useCallback(
    async (item, decision) => {
      try {
        return await ACTIONS[item.kind][decision](item.id)
      } finally {
        await refresh()
      }
    },
    [refresh],
  )

  const items = useMemo(() => toApprovalItems(messages, calls), [messages, calls])
  return { items, decide }
}
