import { LoaderCircle } from 'lucide-react'
import { feedbackMessages as messages } from './feedbackMessages'
import { formatMessage } from '../../lib/messages'

export function LoadingState({
  message,
  label,
  icon: Icon = LoaderCircle,
  size = 20,
  className = '',
  skeleton = false,
}) {
  const text = (label || message || formatMessage(messages.loading)).replace(/\s*[.…]{1,3}\s*$/, '')
  if (skeleton) {
    return (
      <div className={`loading-state loading-state-skeleton ${className}`} role="status">
        <span>{text}…</span>
        <span aria-hidden="true" />
        <span aria-hidden="true" />
        <span aria-hidden="true" />
      </div>
    )
  }
  return (
    <div className={`loading-state ${className}`} role="status">
      <span className="loading-state-icon">
        <Icon size={size} className="loading-state-spinner" aria-hidden="true" />
      </span>
      {text && (
        <span className="loading-state-text">
          {text}
          <span className="loading-state-dots" aria-hidden="true">
            <span />
            <span />
            <span />
          </span>
        </span>
      )}
    </div>
  )
}
