import { useCallback, useEffect, useState } from 'react'
import { MessageSquare, QrCode, Trash2, Bot, Bell, Key, X, Check, CalendarClock, Users } from 'lucide-react'
import { Alert, ConfirmDialog, SectionHeading, SettingsCard } from '../../components/ui'
import {
  fetchWhatsAppStatus,
  disconnectWhatsApp,
  fetchWhatsAppSettings,
  updateWhatsAppSettings,
} from '../../lib/whatsappApi'
import { whatsappSocket } from '../../lib/whatsappSocket'
import { WhatsAppQrModal } from '../../components/whatsapp/WhatsAppQrModal'
import { WhatsAppPrivacyCard } from '../../components/whatsapp/WhatsAppPrivacyCard'
import { useWhatsAppPairing } from '../whatsapp/useWhatsAppPairing'

export function WhatsAppSection() {
  const [status, setStatus] = useState({ connected: false })
  const [settings, setSettings] = useState({
    auto_reply_enabled: false,
    auto_reply_prompt: '',
    auto_schedule_enabled: true,
    auto_schedule_include_groups: false,
    notifications_enabled: true,
  })
  const [promptInput, setPromptInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [disconnectRequested, setDisconnectRequested] = useState(false)
  const [manage, setManage] = useState(false)
  const [loadError, setLoadError] = useState('')
  const [checking, setChecking] = useState(true)

  const handleLinked = useCallback((linked) => {
    setStatus(linked)
    setMessage('WhatsApp connected successfully.')
  }, [])
  const pairing = useWhatsAppPairing({ isConnected: status.connected, onLinked: handleLinked })
  const { closePairing, updateCodes } = pairing

  const loadData = async () => {
    setLoadError('')
    setChecking(true)
    try {
      const [connection, preferences] = await Promise.allSettled([
        fetchWhatsAppStatus({ force: true }),
        fetchWhatsAppSettings(),
      ])
      if (connection.status === 'fulfilled') setStatus(connection.value)
      if (preferences.status === 'fulfilled') {
        setSettings(preferences.value)
        setPromptInput(preferences.value.auto_reply_prompt || '')
      }
      if (connection.status === 'rejected' || preferences.status === 'rejected') {
        setLoadError('Could not refresh WhatsApp connection details or preferences.')
      }
    } finally {
      setChecking(false)
    }
  }

  const handleSavePrompt = () => {
    handleSaveSettings({ auto_reply_prompt: promptInput })
  }

  useEffect(() => {
    loadData()

    const unsubscribe = whatsappSocket.subscribe((event) => {
      if (!event || !event.type) return

      if (event.type === 'qr_update') {
        updateCodes(event.qr_code, event.pairing_code)
      } else if (event.type === 'status_update' || event.type === 'connection_state') {
        setStatus((prev) => ({
          ...prev,
          connected: Boolean(event.connected),
          phone_number: event.phone_number || prev.phone_number,
          push_name: event.push_name || prev.push_name,
        }))
        if (event.connected) {
          closePairing()
          setMessage('WhatsApp connected successfully.')
        }
      }
    })

    return () => {
      unsubscribe()
    }
  }, [closePairing, updateCodes])

  const handleDisconnect = async () => {
    setBusy(true)
    try {
      await disconnectWhatsApp()
      setStatus({ connected: false })
      setManage(false)
      setMessage('WhatsApp disconnected.')
    } catch (error) {
      setMessage(error.message)
    } finally {
      setDisconnectRequested(false)
      setBusy(false)
    }
  }

  const handleSaveSettings = async (updates) => {
    try {
      const saved = await updateWhatsAppSettings(updates)
      setSettings(saved)
      window.dispatchEvent(new CustomEvent('stride:whatsapp-settings-change', { detail: saved }))
      setMessage('WhatsApp settings updated.')
    } catch {
      setMessage('Could not save settings.')
    }
  }

  return (
    <div className="setting-section" id="settings-whatsapp">
      <SectionHeading
        title="WhatsApp"
        description="Connect personal or workspace WhatsApp to chat, receive notifications, and configure Eve AI automations."
      />

      <div className="apps-settings-stack">
        <SettingsCard
          icon={<MessageSquare size={19} />}
          title="WhatsApp Account"
          description="Link your WhatsApp account to sync conversations, contacts, and real-time alerts."
        action={
          status.connected ? (
            <button
              type="button"
              className="secondary-button"
              aria-expanded={manage}
              aria-controls="settings-whatsapp-connection"
              onClick={() => setManage((current) => !current)}
              disabled={busy}
            >
              Manage connection
            </button>
          ) : (
            <button
              type="button"
              onClick={pairing.openPairing}
              disabled={busy || checking || Boolean(loadError)}
            >
              <QrCode size={14} />
              Link Device
            </button>
          )
        }
      >
        <div className="whatsapp-settings-body">
          {loadError && <Alert variant="error">{loadError} <button type="button" className="secondary-button" onClick={loadData}>Retry</button></Alert>}
          {message && (
            <div className="whatsapp-settings-alert" role="status">
              {message}
            </div>
          )}

          <div className="whatsapp-status-card">
            <div className="whatsapp-status-left">
              <div className="whatsapp-status-avatar">
                <MessageSquare size={20} />
              </div>
              <div className="whatsapp-status-info">
                <strong>
                  {checking
                    ? 'Checking connection…'
                    : status.connected
                      ? status.phone_number || 'Linked WhatsApp'
                      : 'Not Connected'}
                </strong>
                <small>
                  {checking
                    ? 'Verifying live WhatsApp session status'
                    : status.connected
                      ? `Device: ${status.push_name || 'Active Session'}`
                      : 'Link via QR code to sync chats with Stride'}
                </small>
              </div>
            </div>
            {status.connected && (
              <span className="whatsapp-status-badge">
                Connected
              </span>
            )}
          </div>
          {status.connected && (
            <div id="settings-whatsapp-connection" hidden={!manage}>
              <p>Stride uses this linked device to sync chats and contacts and send messages from the linked account.</p>
              <button type="button" className="secondary-button" onClick={() => setDisconnectRequested(true)}>
                <Trash2 size={14} /> Disconnect WhatsApp
              </button>
            </div>
          )}
        </div>
      </SettingsCard>

      <SettingsCard
        icon={<Bot size={19} />}
        title="Eve AI WhatsApp Automation"
        description="Configure how Eve interacts with your WhatsApp messages and contacts."
      >
        <div className="whatsapp-settings-body">
          <div className="whatsapp-automation-list">
            <label className="whatsapp-automation-item">
              <div className="whatsapp-automation-left">
                <div className="whatsapp-automation-icon">
                  <Bot size={18} />
                </div>
                <div className="whatsapp-automation-text">
                  <strong>Global Eve Auto-Responder</strong>
                  <small>
                    Allow Eve to draft and auto-respond to incoming WhatsApp inquiries
                  </small>
                </div>
              </div>
              <div className="whatsapp-toggle-switch">
                <input
                  type="checkbox"
                  checked={Boolean(settings.auto_reply_enabled)}
                  onChange={(e) => handleSaveSettings({ auto_reply_enabled: e.target.checked })}
                />
                <span className="whatsapp-toggle-slider" />
              </div>
            </label>

            <label className="whatsapp-automation-item">
              <div className="whatsapp-automation-left">
                <div className="whatsapp-automation-icon">
                  <Bell size={18} />
                </div>
                <div className="whatsapp-automation-text">
                  <strong>Desktop & Push Notifications</strong>
                  <small>
                    Receive instant alerts in Stride when new WhatsApp messages arrive
                  </small>
                </div>
              </div>
              <div className="whatsapp-toggle-switch">
                <input
                  type="checkbox"
                  checked={Boolean(settings.notifications_enabled)}
                  onChange={(e) => handleSaveSettings({ notifications_enabled: e.target.checked })}
                />
                <span className="whatsapp-toggle-slider" />
              </div>
            </label>

            <label className="whatsapp-automation-item">
              <div className="whatsapp-automation-left">
                <div className="whatsapp-automation-icon">
                  <CalendarClock size={18} />
                </div>
                <div className="whatsapp-automation-text">
                  <strong>Auto-Schedule from Messages</strong>
                  <small>
                    Automatically extract todos, deadlines, interviews, and reminders from incoming messages and notify you
                  </small>
                </div>
              </div>
              <div className="whatsapp-toggle-switch">
                <input
                  type="checkbox"
                  checked={settings.auto_schedule_enabled !== false}
                  onChange={(e) => handleSaveSettings({ auto_schedule_enabled: e.target.checked })}
                />
                <span className="whatsapp-toggle-slider" />
              </div>
            </label>

            <label className="whatsapp-automation-item">
              <div className="whatsapp-automation-left">
                <div className="whatsapp-automation-icon">
                  <Users size={18} />
                </div>
                <div className="whatsapp-automation-text">
                  <strong>Include Group Chats in Auto-Scheduling</strong>
                  <small>
                    Also scan incoming WhatsApp group messages for schedulable tasks and events
                  </small>
                </div>
              </div>
              <div className="whatsapp-toggle-switch">
                <input
                  type="checkbox"
                  checked={Boolean(settings.auto_schedule_include_groups)}
                  onChange={(e) => handleSaveSettings({ auto_schedule_include_groups: e.target.checked })}
                />
                <span className="whatsapp-toggle-slider" />
              </div>
            </label>
          </div>

          {/* Eve trigger rule — @eve is the only consent signal (ADR 0064) */}
          <div className="whatsapp-keywords-section">
            <div className="whatsapp-keywords-header">
              <div className="whatsapp-keywords-title">
                <Key size={16} />
                <span>Eve Trigger Rule</span>
              </div>
            </div>
            <p className="whatsapp-keywords-desc">
              Eve only replies in a WhatsApp conversation when the message contains
              an explicit <code className="whatsapp-trigger-code">@eve</code> mention.
              Keywords and owner aliases cannot trigger her, so she never messages a
              contact on your behalf by accident. Eve&apos;s own assistant chat always
              answers you directly.
            </p>
            <div className="whatsapp-trigger-examples">
              <span className="whatsapp-trigger-example is-allowed">
                <Check size={12} />
                <span>@eve summarise this thread</span>
              </span>
              <span className="whatsapp-trigger-example">
                <X size={12} />
                <span>urgent, call me</span>
              </span>
            </div>
          </div>

          {/* Custom Eve Auto-Reply Prompt */}
          <div className="whatsapp-prompt-section">
            <div className="whatsapp-prompt-header">
              <div className="whatsapp-prompt-title">
                <Bot size={16} />
                <span>Eve Auto-Reply Instructions & Personality</span>
              </div>
            </div>
            <p className="whatsapp-prompt-desc">
              Custom instructions guiding how Eve formulates replies when answering questions or replying to trigger keywords.
            </p>
            <textarea
              className="whatsapp-prompt-textarea"
              rows={3}
              placeholder="You are Eve, answering incoming WhatsApp messages concisely on behalf of the user..."
              value={promptInput}
              onChange={(e) => setPromptInput(e.target.value)}
            />
            <div className="whatsapp-prompt-actions">
              <button
                type="button"
                className="whatsapp-prompt-save-btn"
                onClick={handleSavePrompt}
                disabled={promptInput === settings.auto_reply_prompt}
              >
                Save Instructions
              </button>
            </div>
          </div>
        </div>
      </SettingsCard>
      <WhatsAppPrivacyCard connected={status.connected} />
      </div>

      <WhatsAppQrModal
        isOpen={pairing.isOpen}
        onClose={closePairing}
        qrCode={pairing.codes.qr_code}
        pairingCode={pairing.codes.pairing_code}
        errorText={pairing.errorText}
        onRefresh={pairing.openPairing}
        onRequestPairingCode={pairing.requestPairingCode}
        onCheckStatus={pairing.recheck}
        loading={pairing.isLoading}
      />

      <ConfirmDialog
        isOpen={disconnectRequested}
        title="Disconnect WhatsApp?"
        message={`Unlink ${status.phone_number || status.push_name || 'the linked WhatsApp device'}? Stride will stop syncing this account.`}
        confirmLabel="Disconnect WhatsApp"
        onConfirm={handleDisconnect}
        onCancel={() => setDisconnectRequested(false)}
      />
    </div>
  )
}
