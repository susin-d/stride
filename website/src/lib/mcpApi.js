import { API_URL, apiRequest } from './request'

const BASE_PATH = '/mcp'
const OAUTH_PATH = '/mcp/oauth'
const SERVER_NAME = 'stride'

/** Full URL of Stride's MCP endpoint for pasting into AI apps. */
export function mcpEndpointUrl(apiUrl = API_URL, origin = window.location.origin) {
  return new URL(`${apiUrl}${BASE_PATH}`, origin).href
}

/** Makes a token that opens only the MCP server; the answer is the one time it can be read. */
export async function createMcpToken(name) {
  const created = await apiRequest('/tokens', {
    basePath: BASE_PATH,
    method: 'POST',
    body: JSON.stringify({ name }),
    errorMessage: 'Could not create the connection.',
    missingTokenMessage: 'Sign in to connect AI apps.',
  })
  return { token: created.token, expiresAt: created.expires_at }
}

/** What to paste into an AI app so that it can reach Stride. */
export function mcpSetup(token, apiUrl = API_URL, origin = window.location.origin) {
  const url = mcpEndpointUrl(apiUrl, origin)
  const authorization = `Bearer ${token}`
  return {
    command: `claude mcp add --transport http ${SERVER_NAME} ${url} --header "Authorization: ${authorization}"`,
    config: JSON.stringify(
      { mcpServers: { [SERVER_NAME]: { type: 'http', url, headers: { Authorization: authorization } } } },
      null,
      2,
    ),
  }
}

/** List OAuth apps the current user registered for MCP clients (Gemini, Claude, etc.). */
export async function listMcpOAuthClients() {
  return apiRequest('/clients', {
    basePath: OAUTH_PATH,
    method: 'GET',
    errorMessage: 'Could not load OAuth apps.',
    missingTokenMessage: 'Sign in to manage OAuth apps.',
  })
}

/** Create a pre-registered OAuth app (returns client_id + one-time client_secret). */
export async function createMcpOAuthClient(name, redirectUris = []) {
  return apiRequest('/clients', {
    basePath: OAUTH_PATH,
    method: 'POST',
    body: JSON.stringify({ name, redirect_uris: redirectUris }),
    errorMessage: 'Could not create OAuth app.',
    missingTokenMessage: 'Sign in to create OAuth apps.',
  })
}

/** Revoke a pre-registered OAuth app. */
export async function deleteMcpOAuthClient(id) {
  return apiRequest(`/clients/${encodeURIComponent(id)}`, {
    basePath: OAUTH_PATH,
    method: 'DELETE',
    errorMessage: 'Could not revoke OAuth app.',
    missingTokenMessage: 'Sign in to manage OAuth apps.',
  })
}

/** Validate OAuth authorize query params and load the consent screen details. */
export async function getMcpAuthorizeInfo(searchParams) {
  const query = searchParams instanceof URLSearchParams ? searchParams.toString() : String(searchParams || '')
  return apiRequest(`/authorize-info?${query}`, {
    basePath: OAUTH_PATH,
    method: 'GET',
    errorMessage: 'This authorization request is invalid or expired.',
    missingTokenMessage: 'Sign in to authorize this app.',
  })
}

/** Approve an OAuth authorization request and return the client's redirect URL with ?code=… */
export async function approveMcpAuthorize(payload) {
  return apiRequest('/authorize', {
    basePath: OAUTH_PATH,
    method: 'POST',
    body: JSON.stringify(payload),
    errorMessage: 'Could not complete authorization.',
    missingTokenMessage: 'Sign in to authorize this app.',
  })
}
