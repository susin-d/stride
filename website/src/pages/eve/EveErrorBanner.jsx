import { Clock, Info, RotateCcw } from 'lucide-react'

const HINTS = [
  { pattern: /rate limit/i, kind: 'rate', Icon: Clock, hint: 'You can also try a different model.' },
  { pattern: /authentication|api key/i, kind: 'auth', hint: 'Check Settings → AI Models.' },
  { pattern: /model.*not found/i, kind: '', hint: 'Pick another model below.' },
]

export function EveErrorBanner({ message, onRetry }) {
  const { kind = '', Icon = Info, hint = '' } = HINTS.find(({ pattern }) => pattern.test(message)) ?? {}
  return (
    <div className={`eve-error-banner ${kind ? `eve-error-banner--${kind}` : ''}`} role="alert">
      <Icon size={16} aria-hidden="true" />
      <span>{message} {hint}</span>
      {onRetry && (
        <button type="button" className="secondary-button" onClick={onRetry}>
          <RotateCcw size={13} aria-hidden="true" /> Retry
        </button>
      )}
    </div>
  )
}
