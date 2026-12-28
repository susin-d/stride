import '../styles/pages/public-shell.css'
import '../styles/pages/auth-forms.css'
import '../styles/pages/mcp-authorize.css'
import { useEffect, useMemo, useState } from 'react'
import { AuthShell } from '../components/auth/AuthShell'
import { Alert, LoadingState } from '../components/ui'
import { approveMcpAuthorize, getMcpAuthorizeInfo } from '../lib/mcpApi'

function buildDenyRedirect(redirectUri, state) {
  try {
    const target = new URL(redirectUri)
    target.searchParams.set('error', 'access_denied')
    target.searchParams.set('error_description', 'The user denied the authorization request.')
    if (state) target.searchParams.set('state', state)
    return target.toString()
  } catch {
    return null
  }
}

export function McpAuthorizePage({ user, onNavigate }) {
  const params = useMemo(() => new URLSearchParams(window.location.search), [])
  const clientId = params.get('client_id') || ''
  const redirectUri = params.get('redirect_uri') || ''
  const responseType = params.get('response_type') || 'code'
  const scope = params.get('scope') || ''
  const state = params.get('state') || ''
  const resource = params.get('resource') || ''
  const codeChallenge = params.get('code_challenge') || ''
  const codeChallengeMethod = params.get('code_challenge_method') || ''

  const [info, setInfo] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    let active = true
    if (!clientId || !redirectUri) {
      setError('Missing required OAuth parameters (client_id and redirect_uri).')
      setLoading(false)
      return () => { active = false }
    }
    setLoading(true)
    setError('')
    getMcpAuthorizeInfo(params)
      .then((data) => {
        if (active) setInfo(data)
      })
      .catch((err) => {
        if (active) setError(err.message || 'Invalid authorization request.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => { active = false }
  }, [clientId, params, redirectUri])

  const handleApprove = async () => {
    setSubmitting(true)
    setError('')
    try {
      const { redirect_url: redirectUrl } = await approveMcpAuthorize({
        client_id: clientId,
        redirect_uri: redirectUri,
        response_type: responseType,
        scope: scope || null,
        state: state || null,
        resource: resource || null,
        code_challenge: codeChallenge || null,
        code_challenge_method: codeChallengeMethod || null,
      })
      window.location.assign(redirectUrl)
    } catch (err) {
      setError(err.message || 'Could not approve access.')
      setSubmitting(false)
    }
  }

  const handleDeny = () => {
    const denyUrl = info ? buildDenyRedirect(info.redirect_uri, state) : null
    if (denyUrl) {
      window.location.assign(denyUrl)
      return
    }
    onNavigate('/scheduler')
  }

  const panel = {
    kicker: 'Connect AI app (MCP)',
    title: info ? `Authorize ${info.client_name}?` : 'Authorize MCP connection',
    body: 'Review the app details before granting access to your Stride workspace.',
  }

  return (
    <AuthShell panel={panel} onNavigate={onNavigate}>
      <div className="mcp-auth-card">
        {loading && <LoadingState label="Checking authorization request…" />}

        {!loading && error && (
          <>
            <Alert variant="error" title="Authorization cannot continue">
              {error}
            </Alert>
            <button type="button" className="secondary-button" onClick={() => onNavigate('/scheduler')}>
              Return to Stride
            </button>
          </>
        )}

        {!loading && info && (
          <>
            <div className="mcp-auth-summary">
              <div className="mcp-auth-row">
                <span className="mcp-auth-label">Application</span>
                <strong className="mcp-auth-value">{info.client_name}</strong>
              </div>
              <div className="mcp-auth-row">
                <span className="mcp-auth-label">Redirects to</span>
                <span className="mcp-auth-value">{info.redirect_origin}</span>
              </div>
              <div className="mcp-auth-row">
                <span className="mcp-auth-label">Scope</span>
                <span className="mcp-auth-value">{info.scope}</span>
              </div>
            </div>

            <ul className="mcp-auth-scopes">
              <li>Read and update your Stride tasks, calendar, projects, notes, and contacts via MCP.</li>
              <li>WhatsApp messages and calls drafted by this app still require your approval in Stride.</li>
              <li>You can revoke access at any time under Settings → Devices &amp; sessions.</li>
            </ul>

            <div className="mcp-auth-actions">
              <button type="button" className="secondary-button" onClick={handleDeny} disabled={submitting}>
                Cancel
              </button>
              <button type="button" className="primary-button" onClick={handleApprove} disabled={submitting}>
                {submitting ? 'Authorizing…' : 'Allow access'}
              </button>
            </div>

            {user?.email && (
              <p className="mcp-auth-account">Signed in as {user.email}</p>
            )}
          </>
        )}
      </div>
    </AuthShell>
  )
}
