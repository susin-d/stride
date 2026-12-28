import { useEffect, useState } from 'react'
import { Cable, Copy, KeyRound, Trash2 } from 'lucide-react'
import { Alert, FormField, SettingsCard } from '../../components/ui'
import {
  createMcpOAuthClient,
  createMcpToken,
  deleteMcpOAuthClient,
  listMcpOAuthClients,
  mcpEndpointUrl,
  mcpSetup,
} from '../../lib/mcpApi'

const MAX_NAME_LENGTH = 100

function Snippet({ label, text, onCopy }) {
  return (
    <div className="mcp-snippet">
      <div className="mcp-snippet-header">
        <strong>{label}</strong>
        <button type="button" className="secondary-button" onClick={() => onCopy(label, text)}>
          <Copy size={14} aria-hidden="true" /> Copy
        </button>
      </div>
      <pre tabIndex={0} aria-label={label}>{text}</pre>
    </div>
  )
}

export function McpSection() {
  const [name, setName] = useState('')
  const [connection, setConnection] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [copyStatus, setCopyStatus] = useState('')

  const [oauthName, setOauthName] = useState('')
  const [oauthRedirectUri, setOauthRedirectUri] = useState('')
  const [oauthClients, setOauthClients] = useState([])
  const [createdOauth, setCreatedOauth] = useState(null)
  const [oauthBusy, setOauthBusy] = useState(false)
  const [oauthError, setOauthError] = useState('')

  useEffect(() => {
    let active = true
    listMcpOAuthClients()
      .then((rows) => {
        if (active) setOauthClients(Array.isArray(rows) ? rows : [])
      })
      .catch(() => {
        // Unauthenticated or offline; user sees errors on action
      })
    return () => { active = false }
  }, [])

  const copy = async (label, text) => {
    try {
      await navigator.clipboard.writeText(text)
      setCopyStatus(`${label} copied.`)
    } catch (failure) {
      console.error('Could not copy:', failure)
      setCopyStatus('Could not copy. Select the text and copy it yourself.')
    }
  }

  const connect = async (event) => {
    event.preventDefault()
    setBusy(true)
    setError('')
    setCopyStatus('')
    try {
      const { token, expiresAt } = await createMcpToken(name.trim())
      setConnection({ ...mcpSetup(token), name: name.trim(), expiresAt })
      setName('')
    } catch (failure) {
      setError(failure.message)
    } finally {
      setBusy(false)
    }
  }

  const createOAuthApp = async (event) => {
    event.preventDefault()
    setOauthBusy(true)
    setOauthError('')
    setCopyStatus('')
    try {
      const uris = oauthRedirectUri.trim() ? [oauthRedirectUri.trim()] : []
      const created = await createMcpOAuthClient(oauthName.trim(), uris)
      setCreatedOauth(created)
      setOauthClients((prev) => [created, ...prev])
      setOauthName('')
      setOauthRedirectUri('')
    } catch (failure) {
      setOauthError(failure.message)
    } finally {
      setOauthBusy(false)
    }
  }

  const revokeOAuthApp = async (id) => {
    setOauthError('')
    try {
      await deleteMcpOAuthClient(id)
      setOauthClients((prev) => prev.filter((item) => item.id !== id))
      setCreatedOauth((prev) => (prev?.id === id ? null : prev))
    } catch (failure) {
      setOauthError(failure.message)
    }
  }

  const endpointUrl = mcpEndpointUrl()

  return (
    <SettingsCard
      icon={<Cable size={19} />}
      title="AI apps (MCP)"
      description="Let Google Gemini, Claude Code, Cursor and other MCP apps read and change your Stride workspace"
    >
      <div className="mcp-section">
        <div className="mcp-subsection">
          <div className="mcp-subsection-header">
            <KeyRound size={15} aria-hidden="true" />
            <strong>OAuth apps (Google Gemini, Claude, ChatGPT)</strong>
          </div>
          <p className="mcp-note">
            Create an OAuth app to get a Client ID and Client secret for Google Gemini Connectors or other OAuth MCP apps.
          </p>
          <form className="mcp-form" onSubmit={createOAuthApp}>
            <FormField label="App name" htmlFor="mcp-oauth-name">
              <input
                id="mcp-oauth-name"
                type="text"
                value={oauthName}
                onChange={(event) => setOauthName(event.target.value)}
                placeholder="Google Gemini"
                maxLength={MAX_NAME_LENGTH}
                required
              />
            </FormField>
            <FormField label="Redirect URI (optional)" htmlFor="mcp-oauth-redirect">
              <input
                id="mcp-oauth-redirect"
                type="url"
                value={oauthRedirectUri}
                onChange={(event) => setOauthRedirectUri(event.target.value)}
                placeholder="Leave blank to confirm on consent screen"
              />
            </FormField>
            <button type="submit" className="primary-button" disabled={oauthBusy || !oauthName.trim()}>
              {oauthBusy ? 'Creating…' : 'Create OAuth app'}
            </button>
          </form>

          {oauthError && <Alert variant="error">{oauthError}</Alert>}

          {createdOauth && (
            <>
              <Alert variant="warning" title={`Copy the Client secret for ${createdOauth.name} now`}>
                The Client secret is shown only once. Paste these values into Google Gemini&apos;s Connect to an MCP server dialog.
              </Alert>
              <Snippet label="MCP Server URL" text={endpointUrl} onCopy={copy} />
              <Snippet label="Client ID" text={createdOauth.client_id} onCopy={copy} />
              <Snippet label="Client secret" text={createdOauth.client_secret} onCopy={copy} />
            </>
          )}

          {oauthClients.length > 0 && (
            <ul className="mcp-conn-list">
              {oauthClients.map((client) => (
                <li key={client.id} className="mcp-conn-item">
                  <div className="mcp-conn-info">
                    <div className="mcp-conn-title-row">
                      <strong>{client.name}</strong>
                    </div>
                    <span className="mcp-conn-url">{client.client_id}</span>
                  </div>
                  <div className="mcp-conn-actions">
                    <button
                      type="button"
                      className="danger-button"
                      onClick={() => revokeOAuthApp(client.id)}
                      aria-label={`Revoke ${client.name}`}
                    >
                      <Trash2 size={14} aria-hidden="true" /> Revoke
                    </button>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>

        <hr className="mcp-divider" />

        <div className="mcp-subsection">
          <div className="mcp-subsection-header">
            <Cable size={15} aria-hidden="true" />
            <strong>Bearer token (Claude Code, Cursor, Antigravity)</strong>
          </div>
          <form className="mcp-form" onSubmit={connect}>
            <FormField label="App name" htmlFor="mcp-app-name">
              <input
                id="mcp-app-name"
                type="text"
                value={name}
                onChange={(event) => setName(event.target.value)}
                placeholder="Claude Code on my laptop"
                maxLength={MAX_NAME_LENGTH}
                required
              />
            </FormField>
            <button type="submit" className="primary-button" disabled={busy || !name.trim()}>
              {busy ? 'Connecting…' : 'Connect app'}
            </button>
          </form>

          {error && <Alert variant="error">{error}</Alert>}

          {connection && (
            <>
              <Alert variant="warning" title={`Copy the setup for ${connection.name} now`}>
                It contains a secret token that is not shown again. It works until{' '}
                {new Date(connection.expiresAt).toLocaleDateString()}.
              </Alert>
              <Snippet label="Claude Code command" text={connection.command} onCopy={copy} />
              <Snippet label="Configuration for other apps" text={connection.config} onCopy={copy} />
            </>
          )}
        </div>

        {copyStatus && <p className="mcp-note" role="status">{copyStatus}</p>}

        <p className="mcp-note">
          To disconnect an app, revoke it under <a href="#settings-devices">Devices &amp; sessions</a>.
          WhatsApp messages it writes are only sent after you approve them.
        </p>
      </div>
    </SettingsCard>
  )
}
