import { useEffect, useState } from 'react'
import { MessageSquare, Plus, Trash2 } from 'lucide-react'
import { ConfirmDialog, SettingsCard } from '../../components/ui'
import {
  beginGoogleChatOAuth,
  disconnectGoogleChatAccount,
  getGoogleChatAccounts,
} from '../../lib/googleChatApi'
import { formatMessage } from '../../lib/messages'
import { settingsMessages as messages } from './settingsMessages'

export function GoogleChatSection({ user }) {
  const [googleChatAccounts, setGoogleChatAccounts] = useState([])
  const [googleChatBusy, setGoogleChatBusy] = useState(false)
  const [googleChatMessage, setGoogleChatMessage] = useState('')
  const [manage, setManage] = useState(false)
  const [removeRequested, setRemoveRequested] = useState(null)

  const fetchGoogleChatAccounts = () => {
    getGoogleChatAccounts()
      .then(({ accounts }) => {
        setGoogleChatAccounts(accounts || [])
      })
      .catch(() => setGoogleChatAccounts([]))
  }

  useEffect(() => {
    const searchParams = new URLSearchParams(window.location.search)
    const chatResult = searchParams.get('chat')
    const reason = searchParams.get('reason')
    if (chatResult) {
      setGoogleChatMessage(
        chatResult === 'connected'
          ? 'Google Chat account connected successfully.'
          : `Google Chat connection failed: ${reason || 'OAuth authorization failed'}`,
      )
      window.history.replaceState({}, '', window.location.pathname)
    }
    fetchGoogleChatAccounts()
  }, [user?.uid])

  const addGoogleChatAccount = async () => {
    setGoogleChatBusy(true)
    setGoogleChatMessage('')
    try {
      await beginGoogleChatOAuth()
      fetchGoogleChatAccounts()
    } catch (error) {
      setGoogleChatMessage(error.message || 'Google Chat account could not be connected.')
    } finally {
      setGoogleChatBusy(false)
    }
  }

  const removeGoogleChatAccount = async (account) => {
    setGoogleChatBusy(true)
    setGoogleChatMessage('')
    try {
      await disconnectGoogleChatAccount(account.id)
      setGoogleChatAccounts((current) => current.filter((entry) => entry.id !== account.id))
      setGoogleChatMessage(`Disconnected Google Chat for ${account.email}.`)
      setRemoveRequested(null)
    } finally {
      setGoogleChatBusy(false)
    }
  }

  return (
    <>
      <SettingsCard
        className="google-chat-settings-card"
        icon={<MessageSquare size={19} />}
        title="Google Chat"
        description="Connect and manage multiple Google Chat accounts"
        action={
          googleChatAccounts.length > 0 ? (
            <button type="button" className="secondary-button" aria-expanded={manage} aria-controls="settings-googlechat-accounts" onClick={() => setManage((current) => !current)}>
              {formatMessage(messages.manageAccounts)}
            </button>
          ) : (
            <button type="button" className="primary-button" onClick={addGoogleChatAccount} disabled={googleChatBusy}>
              {googleChatBusy ? 'Connecting…' : 'Connect Google Chat'}
            </button>
          )
        }
      >
        <p role="status">{googleChatAccounts.length ? formatMessage(messages.connectedCount, { count: new Intl.NumberFormat().format(googleChatAccounts.length) }) : ''}</p>
        <div className="google-calendar-settings-body" id="settings-googlechat-accounts" hidden={googleChatAccounts.length > 0 && !manage}>
          <p>Access Google Chat spaces and messages through the connected account.</p>
          {googleChatAccounts.length ? (
            <>
              <div className="google-calendar-account-list">
                {googleChatAccounts.map((acc) => (
                  <div className="google-calendar-account" key={acc.id || acc.email}>
                    <span className="google-calendar-avatar">
                      <MessageSquare size={16} />
                    </span>
                    <div>
                      <strong>{acc.display_name || acc.email}</strong>
                      <small>{acc.email} · Google Chat connected</small>
                    </div>
                    <button
                      className="google-calendar-remove"
                      onClick={() => setRemoveRequested(acc)}
                      aria-label={`Disconnect ${acc.email}`}
                    >
                      <Trash2 size={15} />
                    </button>
                  </div>
                ))}
              </div>
              <button className="google-calendar-add-account" onClick={addGoogleChatAccount} disabled={googleChatBusy}>
                <Plus size={14} />
                Add another account
              </button>
            </>
          ) : (
            <p className="google-calendar-empty">
              Connect one or more Google Chat accounts to view spaces, direct messages, and chat across accounts.
            </p>
          )}
          {googleChatMessage && <strong role="status">{googleChatMessage}</strong>}
        </div>
      </SettingsCard>

      <ConfirmDialog
        isOpen={Boolean(removeRequested)}
        title="Disconnect integration?"
        message={removeRequested?.email
          ? `Disconnect ${removeRequested.email} from Stride? You can reconnect it later.`
          : 'Disconnect this integration from Stride? You can reconnect it later.'}
        confirmLabel="Disconnect"
        onCancel={() => setRemoveRequested(null)}
        onConfirm={() => removeGoogleChatAccount(removeRequested)}
      />
    </>
  )
}
