/** Approvals hook — single responsibility: the messages Eve may only send once the user approves them. */
import { useCallback, useEffect, useMemo, useState } from 'react'
import { approveWhatsAppMessage, discardWhatsAppApproval, fetchWhatsAppApprovals, whatsappSocket } from '../../lib'
import { coalesce } from '../../utils/coalesce'
import { WHATSAPP_APPROVALS_EVENT } from '../../utils/eveActions'

const REFRESH_EVENTS = ['approvals_changed', 'reconnected']

export function useWhatsAppApprovals() {
  const [approvals, setApprovals] = useState([])

  const refresh = useMemo(
    () =>
      coalesce(async () => {
        try {
          setApprovals(await fetchWhatsAppApprovals())
        } catch (error) {
          console.error('Could not load the messages waiting for approval:', error)
        }
      }),
    [],
  )

  useEffect(() => {
    const refreshWhenVisible = () => {
      if (!document.hidden) refresh()
    }
    refresh()
    window.addEventListener(WHATSAPP_APPROVALS_EVENT, refresh)
    document.addEventListener('visibilitychange', refreshWhenVisible)
    const unsubscribe = whatsappSocket.subscribe((event) => {
      if (REFRESH_EVENTS.includes(event?.type)) refresh()
    })
    return () => {
      window.removeEventListener(WHATSAPP_APPROVALS_EVENT, refresh)
      document.removeEventListener('visibilitychange', refreshWhenVisible)
      unsubscribe()
    }
  }, [refresh])

  /** Returns the message with its status, which is `failed` when WhatsApp did not take it. */
  const approve = useCallback(
    async (id) => {
      try {
        return await approveWhatsAppMessage(id)
      } finally {
        await refresh()
      }
    },
    [refresh],
  )

  const discard = useCallback(
    async (id) => {
      try {
        await discardWhatsAppApproval(id)
      } finally {
        await refresh()
      }
    },
    [refresh],
  )

  return { approvals, approve, discard }
}
