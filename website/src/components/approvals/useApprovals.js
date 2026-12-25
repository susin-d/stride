/** Approvals hook — single responsibility: what Eve may only send or dial once the user approves it. */
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { approveWhatsAppMessage, discardWhatsAppApproval, whatsappSocket } from '../../lib'
import { approveCall, discardCallApproval } from '../../lib/callsApi'
import { fetchBootstrap, fetchUnifiedApprovals, getCachedBootstrap } from '../../lib/bootstrapApi'
import { coalesce } from '../../utils/coalesce'
import { APPROVALS_EVENT } from '../../utils/eveActions'
import { toApprovalItems } from './approvalItems'

const REFRESH_EVENTS = ['approvals_changed', 'reconnected']
const VISIBILITY_COOLDOWN_MS = 30_000
const ACTIONS = {
  message: { approve: approveWhatsAppMessage, discard: discardWhatsAppApproval },
  call: { approve: approveCall, discard: discardCallApproval },
}

export function useApprovals() {
  const [messages, setMessages] = useState(() => getCachedBootstrap()?.approvals?.whatsapp ?? [])
  const [calls, setCalls] = useState(() => getCachedBootstrap()?.approvals?.calls ?? [])
  const lastFetchedAtRef = useRef(0)

  const refresh = useMemo(() => {
    return coalesce(async () => {
      try {
        const data = await fetchUnifiedApprovals()
        lastFetchedAtRef.current = Date.now()
        setMessages(Array.isArray(data?.whatsapp) ? data.whatsapp : [])
        setCalls(Array.isArray(data?.calls) ? data.calls : [])
      } catch (error) {
        console.error('Could not load what is waiting for approval:', error)
      }
    })
  }, [])

  useEffect(() => {
    let mounted = true
    // Initial hydration shares the single in-flight /api/v1/bootstrap request.
    fetchBootstrap()
      .then((boot) => {
        if (!mounted) return
        if (boot?.approvals) {
          lastFetchedAtRef.current = Date.now()
          setMessages(Array.isArray(boot.approvals.whatsapp) ? boot.approvals.whatsapp : [])
          setCalls(Array.isArray(boot.approvals.calls) ? boot.approvals.calls : [])
        } else {
          refresh()
        }
      })
      .catch(() => {
        if (mounted) refresh()
      })

    const refreshWhenVisible = () => {
      if (document.hidden) return
      // While the WebSocket is live, approvals_changed events push updates in real time.
      if (whatsappSocket.isConnected()) return
      if (Date.now() - lastFetchedAtRef.current < VISIBILITY_COOLDOWN_MS) return
      refresh()
    }

    window.addEventListener(APPROVALS_EVENT, refresh)
    document.addEventListener('visibilitychange', refreshWhenVisible)
    const unsubscribe = whatsappSocket.subscribe((event) => {
      if (REFRESH_EVENTS.includes(event?.type)) refresh()
    })
    return () => {
      mounted = false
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
