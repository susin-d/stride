import { apiRequest } from './request'

const BASE_PATH = '/settings/ai-models'
const ERROR_MESSAGE = 'Could not update AI model settings.'
const TOKEN_MESSAGE = 'Sign in to update AI model settings.'

function request(options = {}) {
  return apiRequest('', {
    basePath: BASE_PATH,
    errorMessage: ERROR_MESSAGE,
    missingTokenMessage: TOKEN_MESSAGE,
    ...options,
  })
}

export function loadAiModels() {
  return request()
}

export async function listProviderModels(provider, apiKey = null) {
  // A typed key goes in a POST body: URLs end up in proxy logs and in the GET cache.
  const typedKeyOptions = apiKey ? { method: 'POST', body: JSON.stringify({ api_key: apiKey }) } : {}
  return apiRequest(`/models/${encodeURIComponent(provider)}`, {
    basePath: BASE_PATH,
    errorMessage: `Could not list models for ${provider}.`,
    missingTokenMessage: TOKEN_MESSAGE,
    // Idempotent discovery — cache 60s + dedup (GET only) prevents thundering herd;
    // retry 429 with backoff (request.js handles Retry-After)
    useCache: true,
    useCacheTtl: 60_000,
    retries: 2,
    ...typedKeyOptions,
  })
}

export function saveAiModelPreference(preference) {
  return request({ method: 'PUT', body: JSON.stringify(preference) })
}