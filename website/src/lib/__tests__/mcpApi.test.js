import { describe, expect, it } from 'vitest'
import { mcpSetup } from '../mcpApi'

describe('mcpSetup', () => {
  it('puts the address and the token into both snippets', () => {
    const { command, config } = mcpSetup('abc', 'https://api.example.com/api/v1', 'https://example.com')
    expect(command).toBe(
      'claude mcp add --transport http stride https://api.example.com/api/v1/mcp --header "Authorization: Bearer abc"',
    )
    expect(JSON.parse(config).mcpServers.stride).toEqual({
      type: 'http',
      url: 'https://api.example.com/api/v1/mcp',
      headers: { Authorization: 'Bearer abc' },
    })
  })

  it('makes a relative API address absolute', () => {
    expect(mcpSetup('abc', '/api/v1', 'https://example.com').command).toContain(' https://example.com/api/v1/mcp ')
  })
})
