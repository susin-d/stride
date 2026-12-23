import { useState } from 'react'
import { Loader, Phone, Video } from 'lucide-react'
import { otherParticipant, participantInitials, participantName } from '../../utils/callDisplay'
import { CallOptionToggle } from './CallOptionToggle'

const MAX_QUICK_PEOPLE = 5

const MODES = [
  { value: 'video', label: 'Video', icon: Video },
  { value: 'audio', label: 'Voice', icon: Phone },
]

const PROVIDERS = [
  { value: 'in_app', label: 'In Stride' },
  { value: 'twilio', label: 'Phone number' },
]

function recentPeople(calls, myUid) {
  const people = new Map()
  for (const call of calls) {
    const person = otherParticipant(call, myUid)
    const identifier = person?.email || person?.uid
    if (identifier && !people.has(identifier)) people.set(identifier, person)
  }
  return [...people].slice(0, MAX_QUICK_PEOPLE)
}

export function CallDialer({ recent, myUid, twilioEnabled, isDialing, onDial }) {
  const [recipient, setRecipient] = useState('')
  const [phoneNumber, setPhoneNumber] = useState('')
  const [mode, setMode] = useState('video')
  const [provider, setProvider] = useState('in_app')
  const byPhone = provider === 'twilio'
  const target = (byPhone ? phoneNumber : recipient).trim()
  const people = byPhone ? [] : recentPeople(recent, myUid)
  const DialIcon = !byPhone && mode === 'video' ? Video : Phone

  const handleSubmit = (event) => {
    event.preventDefault()
    if (!target) return
    if (byPhone) onDial(target, 'audio', 'twilio', target)
    else onDial(target, mode, 'in_app')
  }

  return (
    <section className="calls-card calls-dialer" aria-labelledby="calls-dialer-title">
      <div className="calls-card-header">
        <h2 id="calls-dialer-title">Start a call</h2>
        <div className="calls-dialer-options">
          {twilioEnabled && (
            <CallOptionToggle label="Call through" options={PROVIDERS} value={provider} onChange={setProvider} />
          )}
          {!byPhone && <CallOptionToggle label="Call type" options={MODES} value={mode} onChange={setMode} />}
        </div>
      </div>

      <form className="calls-dialer-form" onSubmit={handleSubmit}>
        <label className="visually-hidden" htmlFor="calls-dialer-target">
          {byPhone ? 'Phone number with country code' : 'Email of the person to call'}
        </label>
        {byPhone ? (
          <input
            key="phone"
            id="calls-dialer-target"
            type="tel"
            placeholder="+14155551234"
            autoComplete="tel"
            value={phoneNumber}
            onChange={(event) => setPhoneNumber(event.target.value)}
          />
        ) : (
          <input
            key="recipient"
            id="calls-dialer-target"
            type="text"
            placeholder="name@example.com"
            autoComplete="email"
            value={recipient}
            onChange={(event) => setRecipient(event.target.value)}
          />
        )}
        <button type="submit" className="primary-button" disabled={!target || isDialing}>
          {isDialing ? <Loader size={16} className="calls-spin" /> : <DialIcon size={16} />}
          <span>Call</span>
        </button>
      </form>

      {people.length > 0 && (
        <ul className="calls-people" aria-label="People you called recently">
          {people.map(([identifier, person]) => (
            <li key={identifier}>
              <button
                type="button"
                className="calls-person"
                onClick={() => setRecipient(identifier)}
                aria-pressed={recipient === identifier}
                title={identifier}
              >
                <span className="calls-avatar" aria-hidden="true">{participantInitials(person)}</span>
                <span>{participantName(person)}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
