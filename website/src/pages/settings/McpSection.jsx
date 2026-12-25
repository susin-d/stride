import { useState } from 'react'
import { Cable, Copy } from 'lucide-react'
import { Alert, FormField, SettingsCard } from '../../components/ui'
import { createMcpToken, mcpSetup } from '../../lib/mcpApi'
import { McpConnectionsCard } from './McpConnectionsCard'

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

  const copy = async (label, text) => {
    try {
      await navigator.clipboard.writeText(text)
      setCopyStatus(`${label} copied.`)
    } catch (failure) {
      console.error('Could not copy:', failure)
      setCopyStatus('Could not copy. Select the text and copy it yourself.')
    }
  }

  return (
    <>
      <McpConnectionsCard />
      <SettingsCard
        icon={<Cable size={19} />}
        title="AI apps (MCP)"
        description="Let Claude Code, Cursor and other MCP apps read and change your Stride workspace"
      >
      <div className="mcp-section">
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
            <p className="mcp-note" role="status">{copyStatus}</p>
          </>
        )}

        <p className="mcp-note">
          To disconnect an app, revoke it under <a href="#settings-devices">Devices &amp; sessions</a>.
          WhatsApp messages it writes are only sent after you approve them.
        </p>
      </div>
      </SettingsCard>
    </>
  )
}
