import { apiRequest } from './request'

const BASE_PATH = '/email'
const ERROR_MESSAGE = 'Email request failed.'
const TOKEN_MESSAGE = 'Sign in to continue.'

function request(path, options = {}) {
  return apiRequest(path, {
    basePath: BASE_PATH,
    errorMessage: ERROR_MESSAGE,
    missingTokenMessage: TOKEN_MESSAGE,
    onFetchError: (error) =>
      new Error(error.message || 'Unable to connect to email service server. Please try again.'),
    ...options,
  })
}

export function sendVerificationEmail() {
  return request('/send-verification', { method: 'POST' })
}

export function confirmEmailVerification(token) {
  return request('/verify-email/confirm', {
    method: 'POST',
    body: JSON.stringify({ token }),
    authRequired: false,
  })
}
