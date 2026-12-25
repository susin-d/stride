import { LoaderCircle } from 'lucide-react'
import { feedbackMessages as messages } from './feedbackMessages'
import { formatMessage } from '../../lib/messages'

export function LoadingState({
  message,
  label,
  icon: Icon = LoaderCircle,
  size = 20,
  className = '',
  bar = false,
  skeleton = false,
}) {
  const text = (label || message || formatMessage(messages.loading)).replace(/\s*[.…]{1,3}\s*$/, '')
  if (bar || skeleton) {
    return (
      <div className={`loading-bar-track ${className}`.trim()} role="status" aria-busy="true">
        <span className="visually-hidden">{text}…</span>
        <span className="loading-bar-fill" aria-hidden="true" />
      </div>
    )
  }
  return (
    <div className={`loading-state ${className}`.trim()} role="status">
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
