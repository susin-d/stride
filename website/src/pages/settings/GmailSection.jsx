import { useCallback, useEffect, useState } from 'react'
import { Loader2, Mail, Unlink } from 'lucide-react'
import { Alert, SettingsCard } from '../../components/ui'
import { beginGmailOAuth, disconnectGmail, getGmailAccounts } from '../../lib/gmailApi'

export function GmailSection() {
  const [accounts, setAccounts] = useState(null) // null = loading
  const [connecting, setConnecting] = useState(false)
  const [disconnecting, setDisconnecting] = useState(false)
  const [error, setError] = useState('')

  const loadAccounts = useCallback(async () => {
    setAccounts(null)
    setError('')
    try {
      const data = await getGmailAccounts()
      setAccounts(data?.accounts || [])
    } catch {
      setAccounts([])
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
      await loadAccounts()
    } catch (err) {
      setError(err.message || 'Could not disconnect Gmail.')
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
    >
      {error && <Alert variant="error" title="Gmail Error">{error}</Alert>}

      {isLoading ? (
        <div className="settings-loading-row">
          <Loader2 size={16} className="mail-spin" />
          <span>Checking connection…</span>
        </div>
      ) : connected ? (
        <div className="gmail-accounts-list">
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
                onClick={() => handleDisconnect(account.id)}
                disabled={disconnecting}
                title="Disconnect"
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
      ) : (
        <button
          type="button"
          className="primary-button"
          onClick={handleConnect}
          disabled={connecting}
        >
          {connecting ? <Loader2 size={15} className="mail-spin" /> : <Mail size={15} />}
          {connecting ? 'Connecting…' : 'Connect Gmail'}
        </button>
      )}
    </SettingsCard>
  )
}
