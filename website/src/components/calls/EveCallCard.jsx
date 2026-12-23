import { useState } from 'react'
import { Bot, PhoneCall, PhoneIncoming } from 'lucide-react'
import { CallOptionToggle } from './CallOptionToggle'

const EVE_IDENTIFIER = 'eve@stride.app'
const EVE_GREETING = 'Hello from Stride Eve'

const RING_TARGETS = [
  { value: 'in_app', label: 'Ring in Stride' },
  { value: 'twilio', label: 'Ring my phone' },
]

export function EveCallCard({ twilioEnabled, isDialing, onDial, onRequestCall }) {
  const [ringTarget, setRingTarget] = useState('in_app')
  const [phoneNumber, setPhoneNumber] = useState('')
  const byPhone = ringTarget === 'twilio'

  const handleRequestCall = () => {
    if (byPhone) onRequestCall?.('audio', 'twilio', phoneNumber.trim(), EVE_GREETING)
    else onRequestCall?.('audio', 'in_app')
  }

  return (
    <section className="calls-card calls-eve" aria-labelledby="calls-eve-title">
      <div className="calls-card-header">
        <h2 id="calls-eve-title"><Bot size={18} aria-hidden="true" /> Talk to Eve</h2>
      </div>
      <p>Talk through your tasks, calendar and projects out loud.</p>

      {twilioEnabled && (
        <CallOptionToggle label="Where Eve calls you" options={RING_TARGETS} value={ringTarget} onChange={setRingTarget} />
      )}
      {byPhone && (
        <input
          type="tel"
          placeholder="+14155551234"
          autoComplete="tel"
          aria-label="Your phone number with country code"
          value={phoneNumber}
          onChange={(event) => setPhoneNumber(event.target.value)}
        />
      )}

      <div className="calls-eve-actions">
        <button type="button" className="calls-eve-button calls-eve-button--main" onClick={() => onDial(EVE_IDENTIFIER, 'audio', 'in_app')} disabled={isDialing}>
          <PhoneCall size={16} />
          <span>Call Eve</span>
        </button>
        <button type="button" className="calls-eve-button" onClick={handleRequestCall} disabled={isDialing || (byPhone && !phoneNumber.trim())}>
          <PhoneIncoming size={16} />
          <span>Have Eve call me</span>
        </button>
      </div>
    </section>
  )
}
