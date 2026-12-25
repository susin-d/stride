import { API_URL, apiRequest } from './request'

const BASE_PATH = '/mcp'
const SERVER_NAME = 'stride'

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
  const url = new URL(`${apiUrl}${BASE_PATH}`, origin).href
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

/* ── External MCP Server Connections (Eve as MCP client) ── */
const CONNECTIONS_BASE = '/mcp/connections'

export async function listMcpConnections() {
  const res = await apiRequest('', {
    basePath: CONNECTIONS_BASE,
    useCache: false,
    errorMessage: 'Could not load MCP connections.',
    missingTokenMessage: 'Sign in to manage MCP connections.',
  })
  return res.connections || []
}

export function addMcpConnection(payload) {
  return apiRequest('', {
    basePath: CONNECTIONS_BASE,
    method: 'POST',
    body: JSON.stringify(payload),
    invalidate: [CONNECTIONS_BASE],
    errorMessage: 'Could not connect MCP server.',
  })
}

export function updateMcpConnection(id, changes) {
  return apiRequest(`/${encodeURIComponent(id)}`, {
    basePath: CONNECTIONS_BASE,
    method: 'PATCH',
    body: JSON.stringify(changes),
    invalidate: [CONNECTIONS_BASE],
    errorMessage: 'Could not update MCP connection.',
  })
}

export function syncMcpConnection(id) {
  return apiRequest(`/${encodeURIComponent(id)}/sync`, {
    basePath: CONNECTIONS_BASE,
    method: 'POST',
    invalidate: [CONNECTIONS_BASE],
    errorMessage: 'Could not sync tools from MCP server.',
  })
}

export function deleteMcpConnection(id) {
  return apiRequest(`/${encodeURIComponent(id)}`, {
    basePath: CONNECTIONS_BASE,
    method: 'DELETE',
    invalidate: [CONNECTIONS_BASE],
    errorMessage: 'Could not remove MCP connection.',
  })
}
