import { Check, Copy } from 'lucide-react'
import { useCopyText } from '../../hooks/useCopyText'

const COPY_LABELS = { idle: 'Copy', copied: 'Copied', failed: 'Could not copy' }

export function CodeBlock({ code, language }) {
  const { status, copy } = useCopyText()
  const Icon = status === 'copied' ? Check : Copy
  return (
    <div className="md-code">
      <div className="md-code-bar">
        <span className="md-code-language">{language || 'text'}</span>
        <button type="button" className="md-code-copy" onClick={() => copy(code)}>
          <Icon size={12} aria-hidden="true" />
          <span aria-live="polite">{COPY_LABELS[status]}</span>
        </button>
      </div>
      <pre className="md-code-block"><code>{code}</code></pre>
    </div>
  )
}
