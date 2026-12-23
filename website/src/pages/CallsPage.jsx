import '../styles/pages/calls-page.css'
import '../styles/pages/calls-layout.css'
import { useCallback, useEffect, useState } from 'react'
import { CallDialer } from '../components/calls/CallDialer'
import { CallScreen } from '../components/calls/CallScreen'
import { EveCallCard } from '../components/calls/EveCallCard'
import { RecentCallsCard } from '../components/calls/RecentCallsCard'
import { ScheduledCallsSection } from '../components/calls/ScheduledCallsSection'
import { PageTemplate } from '../components/ui'
import { getRecentCalls, getTwilioConfig } from '../lib/callsApi'

const ACTIVE_CALL_PHASES = ['dialing', 'connecting', 'active', 'declined', 'ended', 'missed', 'error']

export function CallsPage({ callCenter, user }) {
  const myUid = user?.uid
  const { phase, dial, requestEveCall } = callCenter
  const [twilioEnabled, setTwilioEnabled] = useState(false)
  const [recent, setRecent] = useState([])
  const [loadingRecent, setLoadingRecent] = useState(true)
  const [recentError, setRecentError] = useState('')

  const loadRecent = useCallback(() => {
    setLoadingRecent(true)
    setRecentError('')
    getRecentCalls()
      .then((calls) => setRecent(calls || []))
      .catch((err) => setRecentError(err.message || 'Could not load recent calls.'))
      .finally(() => setLoadingRecent(false))
  }, [])

  useEffect(() => {
    loadRecent()
  }, [loadRecent, phase])

  useEffect(() => {
    getTwilioConfig()
      .then((config) => setTwilioEnabled(Boolean(config?.enabled || config?.configured)))
      .catch(() => setTwilioEnabled(false))
  }, [])

  const inCall = ACTIVE_CALL_PHASES.includes(phase)
  const isDialing = phase === 'dialing' || phase === 'connecting'

  return (
    <PageTemplate title="Calls" className="calls-page">
      {inCall && (
        <div className="calls-session-panel">
          <CallScreen callCenter={callCenter} myUid={myUid} />
        </div>
      )}
      <div className="calls-start" hidden={inCall}>
        <CallDialer
          recent={recent}
          myUid={myUid}
          twilioEnabled={twilioEnabled}
          isDialing={isDialing}
          onDial={dial}
        />
        <EveCallCard
          twilioEnabled={twilioEnabled}
          isDialing={isDialing}
          onDial={dial}
          onRequestCall={requestEveCall}
        />
      </div>
      <div className="calls-lists">
        <RecentCallsCard
          calls={recent}
          myUid={myUid}
          loading={loadingRecent}
          error={recentError}
          onRefresh={loadRecent}
          onCall={(identifier, mode) => dial(identifier, mode, 'in_app')}
        />
        <ScheduledCallsSection />
      </div>
    </PageTemplate>
  )
}
