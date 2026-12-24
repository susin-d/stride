import { ArrowRight, RefreshCw } from 'lucide-react'
import { useEffect, useState } from 'react'
import { startSignup, verifySignup } from '../../lib/authApi'
import { CodeField } from './CodeField'
import { EMPTY_CODE } from './emptyCode'

const RESEND_DELAY_S = 30

/** Second step of signing up: the emailed code shows that the address belongs to whoever chose the password. */
export function SignupCodeForm({ email, password, signupToken, onEdit, onVerified }) {
  const [token, setToken] = useState(signupToken)
  const [digits, setDigits] = useState(EMPTY_CODE)
  const [error, setError] = useState('')
  const [infoMessage, setInfoMessage] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [resendCountdown, setResendCountdown] = useState(RESEND_DELAY_S)

  useEffect(() => {
    if (resendCountdown <= 0) return undefined
    const timer = setTimeout(() => setResendCountdown((seconds) => seconds - 1), 1000)
    return () => clearTimeout(timer)
  }, [resendCountdown])

  const run = async (action, fallbackMessage) => {
    setError('')
    setInfoMessage('')
    setSubmitting(true)
    try {
      await action()
    } catch (failure) {
      setError(failure.message || fallbackMessage)
    } finally {
      setSubmitting(false)
    }
  }

  const verify = (event) => {
    event.preventDefault()
    return run(async () => onVerified(await verifySignup(token, digits.join(''))), 'Could not check the code.')
  }

  const resend = () => run(async () => {
    setToken(await startSignup(email, password))
    setDigits(EMPTY_CODE)
    setResendCountdown(RESEND_DELAY_S)
    setInfoMessage('We sent you a new code.')
  }, 'Could not send a new code.')

  return (
    <form className="auth-form" onSubmit={verify} aria-busy={submitting}>
      <div className="auth-email-badge">
        <span>Code sent to <strong>{email}</strong></span>
        <button type="button" onClick={onEdit} className="auth-change-email-btn">Edit</button>
      </div>
      <CodeField label="6-digit code" digits={digits} onChange={setDigits} />
      <div className="auth-resend-row">
        <button type="button" onClick={resend} disabled={resendCountdown > 0 || submitting} className="auth-resend-btn">
          <RefreshCw size={14} className={submitting ? 'spin' : ''} />
          {resendCountdown > 0 ? `Resend code in ${resendCountdown}s` : 'Resend code'}
        </button>
      </div>
      {infoMessage && <p className="auth-info" role="status">{infoMessage}</p>}
      {error && <p className="auth-error" role="alert">{error}</p>}
      <button className="auth-submit" type="submit" disabled={submitting}>
        {submitting ? 'Please wait…' : 'Confirm and continue'}
        {!submitting && <ArrowRight size={17} />}
      </button>
    </form>
  )
}
