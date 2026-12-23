import { AlertCircle, Phone, PhoneIncoming, PhoneMissed, PhoneOutgoing, RefreshCw, Video } from 'lucide-react'
import {
  callStatusLabel,
  callTimeAgo,
  otherParticipant,
  participantInitials,
  participantName,
} from '../../utils/callDisplay'
import { EmptyState, LoadingState } from '../ui'

function RecentCall({ call, myUid, onCall }) {
  const person = otherParticipant(call, myUid)
  const name = participantName(person)
  const identifier = person?.email || person?.uid
  const outgoing = call.caller?.uid === myUid
  const missed = call.status === 'missed'
  const DirectionIcon = missed ? PhoneMissed : outgoing ? PhoneOutgoing : PhoneIncoming

  return (
    <li className="calls-row">
      <span className="calls-avatar" aria-hidden="true">{participantInitials(person)}</span>
      <span className="calls-row-info">
        <span className="calls-row-title">{name}</span>
        <span className={`calls-row-meta ${missed ? 'missed' : ''}`}>
          <DirectionIcon size={13} aria-hidden="true" />
          <span>{outgoing ? 'Outgoing' : 'Incoming'} · {callStatusLabel(call.status)}</span>
        </span>
      </span>
      <time className="calls-row-time" dateTime={call.updated_at || call.created_at}>
        {callTimeAgo(call.updated_at || call.created_at)}
      </time>
      <span className="calls-row-actions">
        <button type="button" className="icon-button" onClick={() => onCall(identifier, 'audio')} disabled={!identifier} aria-label={`Voice call ${name}`} title="Voice call">
          <Phone size={16} />
        </button>
        <button type="button" className="icon-button" onClick={() => onCall(identifier, 'video')} disabled={!identifier} aria-label={`Video call ${name}`} title="Video call">
          <Video size={16} />
        </button>
      </span>
    </li>
  )
}

export function RecentCallsCard({ calls, myUid, loading, error, onRefresh, onCall }) {
  return (
    <section className="calls-card" aria-labelledby="calls-recent-title">
      <div className="calls-card-header">
        <h2 id="calls-recent-title">Recent calls</h2>
        <button type="button" className="icon-button" onClick={onRefresh} disabled={loading} aria-label="Refresh recent calls" title="Refresh">
          <RefreshCw size={16} className={loading ? 'calls-spin' : ''} />
        </button>
      </div>

      {error && (
        <div className="calls-scheduled-banner error" role="alert">
          <AlertCircle size={16} />
          <span>{error}</span>
        </div>
      )}

      {loading && calls.length === 0 ? (
        <LoadingState label="Loading recent calls…" />
      ) : calls.length > 0 ? (
        <ul className="calls-rows">
          {calls.map((call) => <RecentCall key={call.id} call={call} myUid={myUid} onCall={onCall} />)}
        </ul>
      ) : !error && (
        <EmptyState icon={Phone} title="No calls yet" description="People you call will show up here." />
      )}
    </section>
  )
}
