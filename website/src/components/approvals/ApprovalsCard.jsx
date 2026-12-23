/** Approvals card — single responsibility: let the user approve or discard what Eve wants to do. */
import '../../styles/components/approvals.css'
import { useRef, useState } from 'react'
import { Phone, Send, Trash2 } from 'lucide-react'
import { Alert } from '../ui/Alert'
import { useApprovals } from './useApprovals'

const NOT_DELIVERED = 'WhatsApp did not take the message. You can try again in the chat.'
const APPROVE_BUTTONS = {
  message: { Icon: Send, label: 'Approve and send' },
  call: { Icon: Phone, label: 'Approve and call' },
}

function Approval({ item, busyId, onDecide }) {
  const { Icon, label } = APPROVE_BUTTONS[item.kind]
  return (
    <article className="approval" aria-busy={busyId === item.id}>
      <p className="approval-recipient">
        {item.title} to <strong>{item.target}</strong>
      </p>
      <p className="approval-text">{item.text}</p>
      {item.note && <p className="approval-note">{item.note}</p>}
      <div className="approval-actions">
        <button type="button" className="secondary-button" disabled={busyId !== null} onClick={() => onDecide(item, 'discard')}>
          <Trash2 size={14} /> Discard
        </button>
        <button type="button" className="primary-button" disabled={busyId !== null} onClick={() => onDecide(item, 'approve')}>
          <Icon size={14} /> {busyId === item.id ? 'Working...' : label}
        </button>
      </div>
    </article>
  )
}

export function ApprovalsCard() {
  const { items, decide } = useApprovals()
  const [busyId, setBusyId] = useState(null)
  const [errorText, setErrorText] = useState('')
  // A second click can come before the buttons are drawn as disabled.
  const isDecidingRef = useRef(false)

  const handleDecide = async (item, decision) => {
    if (isDecidingRef.current) return
    isDecidingRef.current = true
    setBusyId(item.id)
    setErrorText('')
    try {
      const result = await decide(item, decision)
      if (result?.status === 'failed') setErrorText(NOT_DELIVERED)
    } catch (error) {
      console.error('Could not handle the approval:', error)
      setErrorText(error.message)
    } finally {
      isDecidingRef.current = false
      setBusyId(null)
    }
  }

  if (items.length === 0 && !errorText) return null
  return (
    <section className="approvals" aria-label="Waiting for your approval">
      {errorText && (
        <Alert variant="error" onDismiss={() => setErrorText('')}>
          {errorText}
        </Alert>
      )}
      {items.length > 0 && (
        <h2 className="approvals-title" role="status">
          {items.length === 1 ? 'Eve needs your approval' : `Eve needs your approval for ${items.length} things`}
        </h2>
      )}
      {items.map((item) => (
        <Approval key={item.id} item={item} busyId={busyId} onDecide={handleDecide} />
      ))}
    </section>
  )
}
