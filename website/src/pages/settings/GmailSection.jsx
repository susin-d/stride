import { useCallback, useEffect, useState } from 'react'
import { Loader2, Mail, Unlink } from 'lucide-react'
import { Alert, ConfirmDialog, SettingsCard } from '../../components/ui'
import { beginGmailOAuth, disconnectGmail, getGmailAccounts } from '../../lib/gmailApi'
import { formatMessage } from '../../lib/messages'
import { settingsMessages as messages } from './settingsMessages'

export function GmailSection() {
  const [accounts, setAccounts] = useState(null) // null = loading
  const [connecting, setConnecting] = useState(false)
  const [disconnecting, setDisconnecting] = useState(false)
  const [error, setError] = useState('')
  const [manage, setManage] = useState(false)
  const [disconnectTarget, setDisconnectTarget] = useState(null)

  const loadAccounts = useCallback(async () => {
    setError('')
    try {
      const data = await getGmailAccounts()
      setAccounts(data?.accounts || [])
    } catch (failure) {
      setError(failure.message || 'Could not check Gmail connections.')
    }
  }, [])

  useEffect(() => { loadAccounts() }, [loadAccounts])

  const handleConnect = async () => {
    setConnecting(true)
    setError('')
    try {
      await beginGmailOAuth()
      await loadAccounts()
    } catch (err) {
      setError(err.message || 'Could not connect Gmail.')
    } finally {
      setConnecting(false)
    }
  }

  const handleDisconnect = async (accountId) => {
    setDisconnecting(true)
    setError('')
    try {
      await disconnectGmail(accountId)
      setAccounts((current) => current?.filter(({ id }) => id !== accountId))
      setDisconnectTarget(null)
    } finally {
      setDisconnecting(false)
    }
  }

  const isLoading = accounts === null
  const connected = accounts && accounts.length > 0

  return (
    <SettingsCard
      icon={<Mail size={19} />}
      title="Gmail"
      description="Connect your Gmail account to read, reply, archive, and schedule emails directly in Stride."
      action={
        connected ? (
          <button type="button" className="secondary-button" aria-expanded={manage} aria-controls="settings-gmail-accounts" onClick={() => setManage((current) => !current)}>
            {formatMessage(messages.manageAccounts)}
          </button>
        ) : accounts ? (
          <button
            type="button"
            className="primary-button"
            onClick={handleConnect}
            disabled={connecting}
          >
            {connecting ? <Loader2 size={15} className="mail-spin" /> : <Mail size={15} />}
            {connecting ? 'Connecting…' : 'Connect Gmail'}
          </button>
        ) : null
      }
    >
      {error && <Alert variant="error" title="Gmail error">{error} <button type="button" className="secondary-button" onClick={loadAccounts}>Retry connection check</button></Alert>}

      {isLoading && !error ? (
        <div className="settings-loading-row">
          <Loader2 size={16} className="mail-spin" />
          <span>Checking connection…</span>
        </div>
      ) : connected ? (
        <>
        <p role="status">{formatMessage(messages.connectedCount, { count: new Intl.NumberFormat().format(accounts.length) })}</p>
        <div className="gmail-accounts-list" id="settings-gmail-accounts" hidden={!manage}>
          <p>Gmail access allows Stride to read, send, and organize messages in the connected mailbox.</p>
          {accounts.map((account) => (
            <div key={account.id} className="gmail-account-row">
              {account.avatar_url ? (
                <img
                  src={account.avatar_url}
                  alt={account.name || account.email}
                  className="gmail-account-avatar"
                />
              ) : (
                <div className="gmail-account-avatar gmail-account-avatar--placeholder">
                  {(account.name || account.email || '?').charAt(0).toUpperCase()}
                </div>
              )}
              <div className="gmail-account-info">
                {account.name && <span className="gmail-account-name">{account.name}</span>}
                <span className="gmail-account-email">{account.email}</span>
              </div>
              <button
                type="button"
                className="secondary-button"
                onClick={() => setDisconnectTarget(account)}
                disabled={disconnecting}
                aria-label={`Disconnect ${account.email}`}
              >
                {disconnecting ? <Loader2 size={14} className="mail-spin" /> : <Unlink size={14} />}
                Disconnect
              </button>
            </div>
          ))}
          <button
            type="button"
            className="secondary-button"
            onClick={handleConnect}
            disabled={connecting}
          >
            {connecting ? <Loader2 size={14} className="mail-spin" /> : <Mail size={14} />}
            {connecting ? 'Connecting…' : 'Add another account'}
          </button>
        </div>
        </>
      ) : null}
      <ConfirmDialog
        isOpen={Boolean(disconnectTarget)}
        title="Disconnect Gmail account?"
        message={disconnectTarget ? `Stride will stop accessing Gmail for ${disconnectTarget.email}. You can reconnect this account later.` : ''}
        confirmLabel="Disconnect Gmail"
        onCancel={() => setDisconnectTarget(null)}
        onConfirm={() => handleDisconnect(disconnectTarget.id)}
      />
    </SettingsCard>
  )
}
