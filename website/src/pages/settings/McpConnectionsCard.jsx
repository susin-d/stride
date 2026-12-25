import { useCallback, useEffect, useState } from 'react'
import { PlugZap, RefreshCw, Trash2 } from 'lucide-react'
import { Alert, Badge, FormField, LoadingState, SettingsCard } from '../../components/ui'
import {
  addMcpConnection,
  deleteMcpConnection,
  listMcpConnections,
  syncMcpConnection,
  updateMcpConnection,
} from '../../lib/mcpApi'

export function McpConnectionsCard() {
  const [connections, setConnections] = useState([])
  const [loading, setLoading] = useState(true)
  const [name, setName] = useState('')
  const [url, setUrl] = useState('')
  const [authHeaderName, setAuthHeaderName] = useState('Authorization')
  const [authHeaderValue, setAuthHeaderValue] = useState('')
  const [saving, setSaving] = useState(false)
  const [syncingId, setSyncingId] = useState(null)
  const [error, setError] = useState('')

  const reload = useCallback(async () => {
    try {
      setConnections(await listMcpConnections())
      setError('')
    } catch (failure) {
      setError(failure.message)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    reload()
  }, [reload])

  const handleAdd = async (event) => {
    event.preventDefault()
    if (!name.trim() || !url.trim() || saving) return
    setSaving(true)
    setError('')
    try {
      await addMcpConnection({
        name: name.trim(),
        url: url.trim(),
        auth_header_name: authHeaderName.trim() || 'Authorization',
        auth_header_value: authHeaderValue.trim() || null,
      })
      setName('')
      setUrl('')
      setAuthHeaderValue('')
      await reload()
    } catch (failure) {
      setError(failure.message)
    } finally {
      setSaving(false)
    }
  }

  const handleToggle = async (conn) => {
    try {
      await updateMcpConnection(conn.id, { enabled: !conn.enabled })
      await reload()
    } catch (failure) {
      setError(failure.message)
    }
  }

  const handleSync = async (id) => {
    setSyncingId(id)
    setError('')
    try {
      await syncMcpConnection(id)
      await reload()
    } catch (failure) {
      setError(failure.message)
    } finally {
      setSyncingId(null)
    }
  }

  const handleDelete = async (id) => {
    try {
      await deleteMcpConnection(id)
      await reload()
    } catch (failure) {
      setError(failure.message)
    }
  }

  return (
    <SettingsCard
      icon={<PlugZap size={19} />}
      title="External MCP servers"
      description="Connect external HTTP MCP servers so Eve can discover and use their tools directly in chat"
    >
      <div className="mcp-section">
        {loading && <LoadingState label="Loading MCP connections" bar />}
        <form className="mcp-conn-form" onSubmit={handleAdd}>
          <div className="mcp-conn-grid">
            <FormField label="Server name" htmlFor="mcp-conn-name">
              <input
                id="mcp-conn-name"
                type="text"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Linear, Notion, Context7…"
                maxLength={80}
                required
              />
            </FormField>
            <FormField label="Server URL (HTTP / Streamable HTTP)" htmlFor="mcp-conn-url">
              <input
                id="mcp-conn-url"
                type="url"
                value={url}
                onChange={(e) => setUrl(e.target.value)}
                placeholder="https://mcp.example.com/mcp"
                maxLength={500}
                required
              />
            </FormField>
            <FormField label="Auth header (optional)" htmlFor="mcp-conn-header">
              <input
                id="mcp-conn-header"
                type="text"
                value={authHeaderName}
                onChange={(e) => setAuthHeaderName(e.target.value)}
                placeholder="Authorization"
                maxLength={80}
              />
            </FormField>
            <FormField label="Auth token / header value (optional)" htmlFor="mcp-conn-secret">
              <input
                id="mcp-conn-secret"
                type="password"
                value={authHeaderValue}
                onChange={(e) => setAuthHeaderValue(e.target.value)}
                placeholder="Bearer sk-…"
                autoComplete="off"
                maxLength={2000}
              />
            </FormField>
          </div>
          <div className="mcp-conn-submit">
            <button type="submit" className="primary-button" disabled={saving || !name.trim() || !url.trim()}>
              {saving ? 'Connecting & discovering tools…' : 'Add MCP server'}
            </button>
          </div>
        </form>

        {error && <Alert variant="error" onDismiss={() => setError('')}>{error}</Alert>}

        {connections.length > 0 && (
          <ul className="mcp-conn-list">
            {connections.map((conn) => (
              <li key={conn.id} className={`mcp-conn-item ${conn.enabled ? '' : 'is-off'}`}>
                <div className="mcp-conn-info">
                  <div className="mcp-conn-title-row">
                    <strong>{conn.name}</strong>
                    <Badge>{conn.tool_count} {conn.tool_count === 1 ? 'tool' : 'tools'}</Badge>
                    {conn.has_auth && <Badge>Auth</Badge>}
                  </div>
                  <code className="mcp-conn-url">{conn.url}</code>
                  {conn.last_error && <p className="mcp-conn-error">{conn.last_error}</p>}
                </div>
                <div className="mcp-conn-actions">
                  <label className="mcp-conn-toggle">
                    <input
                      type="checkbox"
                      checked={conn.enabled}
                      onChange={() => handleToggle(conn)}
                    />
                    <span>{conn.enabled ? 'On' : 'Off'}</span>
                  </label>
                  <button
                    type="button"
                    className="icon-button"
                    onClick={() => handleSync(conn.id)}
                    disabled={syncingId === conn.id}
                    aria-label={`Sync tools from ${conn.name}`}
                    title="Re-discover tools"
                  >
                    <RefreshCw size={14} className={syncingId === conn.id ? 'mcp-spin' : ''} />
                  </button>
                  <button
                    type="button"
                    className="icon-button"
                    onClick={() => handleDelete(conn.id)}
                    aria-label={`Remove ${conn.name}`}
                    title="Remove server"
                  >
                    <Trash2 size={14} />
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>
    </SettingsCard>
  )
}
