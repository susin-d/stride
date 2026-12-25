import '../styles/pages/sources.css'
import { useCallback, useEffect, useState } from 'react'
import {
  Bot,
  CalendarDays,
  CheckCircle2,
  Clock3,
  Link2,
  Plus,
  RefreshCw,
  Trash2,
  Webhook,
} from 'lucide-react'
import { Alert, CustomDropdown, EmptyState, LoadingState, Modal, PageTemplate } from '../components/ui'
import {
  createSchedulerSource,
  deleteSchedulerSource,
  listSchedulerSources,
  syncSchedulerSource,
  updateSchedulerSource,
} from '../lib/sourcesApi'

function SourceBrandMark({ id }) {
  if (id === 'gmail') {
    return (
      <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true">
        <path fill="#EA4335" d="M20 18h-2V9.25L12 13.5 6 9.25V18H4V6h1.2l6.8 4.8L18.8 6H20v12Z" />
        <path fill="#FBBC05" d="M4 6h1.2l6.8 4.8V13.5L4 9.25V6Z" opacity="0.9" />
        <path fill="#34A853" d="M20 6h-1.2L12 10.8v2.7l8-4.25V6Z" opacity="0.9" />
      </svg>
    )
  }
  if (id === 'whatsapp') {
    return (
      <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true">
        <path
          fill="#25D366"
          d="M12 2a10 10 0 0 0-8.6 15.1L2 22l5-1.3A10 10 0 1 0 12 2Zm5.6 14.1c-.2.6-1.3 1.2-1.8 1.2-.5 0-1 .2-3.5-.8-3-1.2-4.9-4.2-5-4.4-.2-.2-1.2-1.6-1.2-3 0-1.4.7-2.1 1-2.4.2-.3.5-.3.7-.3h.5c.2 0 .4 0 .6.4l.8 1.9c.1.2.1.4 0 .6l-.4.6c-.1.2-.3.4-.1.7.2.3.8 1.3 1.8 2.1 1.2 1.1 2.2 1.4 2.5 1.6.3.1.5.1.7-.1l.8-.9c.2-.2.4-.2.6-.1l1.9.9c.2.1.4.2.5.4.1.2.1.8-.1 1.4Z"
        />
      </svg>
    )
  }
  if (id === 'google_calendar') {
    return (
      <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true">
        <rect x="3" y="4" width="18" height="17" rx="3" fill="#4285F4" />
        <rect x="6" y="8" width="12" height="10" rx="1.5" fill="#FFFFFF" />
        <path fill="#1967D2" d="M9.5 15.5v-1.2h1.4v-2.4l-1.2.8-.6-1 2-.9h1.1v3.5h1.2v1.2H9.5Z" />
      </svg>
    )
  }
  if (id === 'google_chat') {
    return (
      <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true">
        <path fill="#00AC47" d="M5 4h11a3 3 0 0 1 3 3v7a3 3 0 0 1-3 3H9l-4 3V4Z" />
        <path fill="#00832D" d="M16 4h3a2 2 0 0 1 2 2v11l-4-3h-1V4Z" opacity="0.85" />
      </svg>
    )
  }
  if (id === 'webhook') return <Webhook size={16} aria-hidden="true" />
  if (id === 'ics_url' || id === 'outlook_ics') return <CalendarDays size={16} aria-hidden="true" />
  if (id === 'calls') return <Bot size={16} aria-hidden="true" />
  return <Link2 size={16} aria-hidden="true" />
}

const BUILTIN_SOURCES = [
  { id: 'gmail', name: 'Gmail', desc: 'AI inbox scan for tasks, meetings & deadlines', route: 'mails' },
  { id: 'whatsapp', name: 'WhatsApp', desc: 'Background message & self-chat auto-scheduling', route: 'whatsapp' },
  { id: 'google_calendar', name: 'Google Calendar', desc: 'Busy constraints & opt-in two-way event sync', route: 'calendar' },
  { id: 'google_chat', name: 'Google Chat', desc: 'Spaces & DMs action item extraction', route: 'chats' },
  { id: 'calls', name: 'Calls & Eve Voice', desc: 'Extract commitments from call transcripts', route: 'calls' },
]

export function SourcesPage({ onNavigate }) {
  const [sources, setSources] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [statusMsg, setStatusMsg] = useState('')
  const [addOpen, setAddOpen] = useState(false)
  const [provider, setProvider] = useState('ics_url')
  const [label, setLabel] = useState('')
  const [configValue, setConfigValue] = useState('')
  const [extraId, setExtraId] = useState('')
  const [autoApply, setAutoApply] = useState(false)
  const [saving, setSaving] = useState(false)
  const [createdSecret, setCreatedSecret] = useState(null)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const list = await listSchedulerSources()
      setSources(Array.isArray(list) ? list : [])
    } catch (err) {
      setError(err.message || 'Could not load sources.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    load()
  }, [load])

  const handleCreate = async (e) => {
    e.preventDefault()
    if (!label.trim() || saving) return
    setSaving(true)
    setError('')
    try {
      const config = {}
      if (provider === 'ics_url' || provider === 'outlook_ics') config.url = configValue.trim()
      if (provider === 'notion') {
        config.token = configValue.trim()
        if (extraId.trim()) config.database_id = extraId.trim()
      }
      if (provider === 'slack' || provider === 'discord') {
        config.token = configValue.trim()
        config.channel_id = extraId.trim()
      }
      const created = await createSchedulerSource({
        provider,
        label: label.trim(),
        auto_apply: autoApply,
        config,
      })
      if (created.webhook_secret) {
        setCreatedSecret({ url: created.webhook_url, secret: created.webhook_secret })
      }
      setLabel('')
      setConfigValue('')
      setExtraId('')
      setAddOpen(false)
      setStatusMsg(`Connected source “${created.label}”.`)
      await load()
    } catch (err) {
      setError(err.message || 'Could not create source.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <PageTemplate
      title="Sources"
      description="Connect every calendar, inbox, chat, and webhook that feeds your AI Timetable & Triage Queue."
      actions={
        <button type="button" className="primary-button" onClick={() => setAddOpen(true)}>
          <Plus size={14} />
          <span>Add Connector</span>
        </button>
      }
      notices={
        <>
          {error && <Alert variant="error" onDismiss={() => setError('')}>{error}</Alert>}
          {statusMsg && <Alert variant="success" onDismiss={() => setStatusMsg('')}>{statusMsg}</Alert>}
          {createdSecret && (
            <Alert variant="info" onDismiss={() => setCreatedSecret(null)}>
              Webhook created — URL: <code>{createdSecret.url}</code> · Secret (copy now): <code>{createdSecret.secret}</code>
            </Alert>
          )}
        </>
      }
      overlays={
        <Modal
          isOpen={addOpen}
          onClose={() => setAddOpen(false)}
          subtitle="External Source"
          title="Connect feed or webhook"
        >
          <form className="sources-form" onSubmit={handleCreate}>
            <label className="input-label">Connector Type</label>
            <CustomDropdown
              value={provider}
              onChange={setProvider}
              ariaLabel="Connector provider"
              options={[
                { value: 'ics_url', label: 'ICS / iCal Calendar URL' },
                { value: 'outlook_ics', label: 'Outlook / Canvas ICS Feed' },
                { value: 'webhook', label: 'Signed Webhook (Zapier / n8n / Custom)' },
                { value: 'notion', label: 'Notion Integration Token' },
                { value: 'slack', label: 'Slack Channel (Bot Token)' },
                { value: 'discord', label: 'Discord Channel (Bot Token)' },
              ]}
            />

            <label className="input-label">Label</label>
            <input
              className="form-input"
              value={label}
              onChange={(e) => setLabel(e.target.value)}
              placeholder="e.g. University Timetable or Work Slack"
              required
            />

            {provider !== 'webhook' && (
              <>
                <label className="input-label">
                  {provider.includes('ics') ? 'Feed URL (https://...)' : 'API / Bot Token'}
                </label>
                <input
                  className="form-input"
                  type={provider.includes('ics') ? 'url' : 'password'}
                  value={configValue}
                  onChange={(e) => setConfigValue(e.target.value)}
                  required
                />
              </>
            )}

            {(provider === 'notion' || provider === 'slack' || provider === 'discord') && (
              <>
                <label className="input-label">
                  {provider === 'notion' ? 'Database ID (optional)' : 'Channel ID'}
                </label>
                <input
                  className="form-input"
                  value={extraId}
                  onChange={(e) => setExtraId(e.target.value)}
                  required={provider !== 'notion'}
                />
              </>
            )}

            <label className="sources-checkbox">
              <input
                type="checkbox"
                checked={autoApply}
                onChange={(e) => setAutoApply(e.target.checked)}
              />
              <span>Auto-apply extracted items directly to timetable</span>
            </label>

            <div className="sources-form-actions">
              <button type="button" className="secondary-button" onClick={() => setAddOpen(false)}>
                Cancel
              </button>
              <button type="submit" className="primary-button" disabled={saving}>
                {saving ? 'Connecting…' : 'Connect'}
              </button>
            </div>
          </form>
        </Modal>
      }
    >
      <div className="sources-section">
        <h2>Native Stride &amp; Google Channels</h2>
        <div className="sources-grid">
          {BUILTIN_SOURCES.map((src) => (
            <article key={src.id} className="sources-card" data-source={src.id}>
              <div className="sources-card-head">
                <span className={`sources-icon-badge is-${src.id}`}>
                  <SourceBrandMark id={src.id} />
                </span>
                <strong>{src.name}</strong>
                <span className="sources-badge is-active">
                  <CheckCircle2 size={11} /> Active
                </span>
              </div>
              <p>{src.desc}</p>
              <button
                type="button"
                className="secondary-button sources-card-btn"
                onClick={() => onNavigate?.(src.route)}
              >
                Open {src.name}
              </button>
            </article>
          ))}
        </div>
      </div>
      <div className="sources-section">
        <h2>External Feeds &amp; Connectors</h2>
        {loading && sources.length === 0 ? (
          <LoadingState label="Loading connectors…" bar />
        ) : sources.length === 0 ? (
          <EmptyState
            icon={Webhook}
            title="No external connectors yet"
            description="Add an Outlook/Canvas ICS feed, signed Webhook, Notion database, Slack, or Discord channel."
          />
        ) : (
          <div className="sources-grid">
            {sources.map((src) => {
              const statusClass = src.last_error
                ? 'is-error'
                : src.auto_apply
                  ? 'is-active'
                  : 'is-pending'
              return (
                <article key={src.id} className="sources-card" data-provider={src.provider}>
                  <div className="sources-card-head">
                    <span className={`sources-icon-badge is-${src.provider}`}>
                      <SourceBrandMark id={src.provider} />
                    </span>
                    <strong>{src.label}</strong>
                    <span className={`sources-badge ${statusClass}`}>
                      {src.auto_apply ? <CheckCircle2 size={11} /> : <Clock3 size={11} />}
                      {src.provider}
                    </span>
                  </div>
                  <p>
                    {src.auto_apply ? 'Auto-applies to timetable' : 'Stages in AI Triage Inbox'}
                    {src.last_error ? ` · Error: ${src.last_error}` : ''}
                  </p>
                  <div className="sources-card-actions">
                    {src.provider !== 'webhook' && (
                      <button
                        type="button"
                        className="secondary-button sources-card-btn"
                        onClick={async () => {
                          try {
                            const res = await syncSchedulerSource(src.id)
                            setStatusMsg(`Synced ${src.label}: ${res.extracted} item(s).`)
                            await load()
                          } catch (err) {
                            setError(err.message || 'Sync failed.')
                          }
                        }}
                      >
                        <RefreshCw size={13} /> Sync
                      </button>
                    )}
                    <button
                      type="button"
                      className="secondary-button sources-card-btn"
                      onClick={async () => {
                        await updateSchedulerSource(src.id, { auto_apply: !src.auto_apply })
                        await load()
                      }}
                    >
                      {src.auto_apply ? 'Switch to Triage' : 'Enable Auto-Apply'}
                    </button>
                    <button
                      type="button"
                      className="icon-button"
                      aria-label={`Remove ${src.label}`}
                      onClick={async () => {
                        await deleteSchedulerSource(src.id)
                        await load()
                      }}
                    >
                      <Trash2 size={14} />
                    </button>
                  </div>
                </article>
              )
            })}
          </div>
        )}
      </div>
    </PageTemplate>
  )
}
