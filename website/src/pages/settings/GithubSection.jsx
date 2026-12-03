import { useEffect, useState } from 'react'
import { GitFork } from 'lucide-react'
import { ConfirmDialog, SettingsCard } from '../../components/ui'
import {
  beginGithubOAuth,
  disconnectGithub,
  getGithubStatus,
} from '../../lib/githubApi'
import { formatMessage } from '../../lib/messages'
import { settingsMessages as messages } from './settingsMessages'

export function GithubSection({ user }) {
  const [githubConnected, setGithubConnected] = useState(false)
  const [githubBusy, setGithubBusy] = useState(false)
  const [githubMessage, setGithubMessage] = useState('')
  const [confirmDisconnect, setConfirmDisconnect] = useState(false)
  const [manage, setManage] = useState(false)

  useEffect(() => {
    let active = true
    const searchParams = new URLSearchParams(window.location.search)
    const result = searchParams.get('github')
    const reason = searchParams.get('reason')
    if (result) {
      setGithubMessage(
        result === 'connected'
          ? 'GitHub connected successfully.'
          : `GitHub connection failed: ${reason || 'OAuth authorization failed'}`,
      )
      window.history.replaceState({}, '', window.location.pathname)
    }
    getGithubStatus()
      .then(({ connected }) => {
        if (active) setGithubConnected(connected)
      })
      .catch((error) => {
        if (active) setGithubMessage(error.message)
      })
    return () => {
      active = false
    }
  }, [user?.uid])

  const connect = async () => {
    setGithubBusy(true)
    setGithubMessage('')
    try {
      await beginGithubOAuth()
    } catch (error) {
      setGithubMessage(error.message)
    } finally {
      setGithubBusy(false)
    }
  }

  return (
    <>
      <SettingsCard
        className="github-settings-card"
        icon={<GitFork size={19} />}
        title="GitHub"
        description="Import repositories and live contribution stats"
        action={githubConnected ? (
          <button type="button" className="secondary-button" aria-expanded={manage} aria-controls="settings-github-account" onClick={() => setManage((current) => !current)}>{formatMessage(messages.manageConnection)}</button>
        ) : (
          <button type="button" className="primary-button" disabled={githubBusy} onClick={connect}>{githubBusy ? 'Connecting…' : 'Connect GitHub'}</button>
        )}
      >
        <div className="github-settings-copy">
          {githubConnected && <p>GitHub connected</p>}
          <div id="settings-github-account" hidden={!githubConnected || !manage}>
            <p>Stride requests access to your GitHub profile and repositories to import projects and contribution activity.</p>
            <button type="button" className="secondary-button" onClick={() => setConfirmDisconnect(true)}>Disconnect GitHub</button>
          </div>
          {githubMessage && <strong role="status">{githubMessage}</strong>}
        </div>
      </SettingsCard>

      <ConfirmDialog
        isOpen={confirmDisconnect}
        title="Disconnect integration?"
        message="Disconnect GitHub from Stride? You can reconnect it later."
        confirmLabel="Disconnect"
        onCancel={() => setConfirmDisconnect(false)}
        onConfirm={async () => {
          await disconnectGithub()
          setGithubConnected(false)
          setGithubMessage('GitHub disconnected.')
          setConfirmDisconnect(false)
        }}
      />
    </>
  )
}
