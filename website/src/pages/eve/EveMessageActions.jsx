import { Check, Copy, Pencil, RotateCcw } from 'lucide-react'
import { useCopyText } from '../../hooks/useCopyText'

const COPY_LABELS = { idle: 'Copy message', copied: 'Copied', failed: 'Could not copy' }

export function EveMessageActions({ content, isBusy, onEdit, onRetry }) {
  const { status, copy } = useCopyText()
  const CopyIcon = status === 'copied' ? Check : Copy
  return (
    <div className="eve-message-actions">
      {content && (
        <button type="button" className="eve-message-action" onClick={() => copy(content)} aria-label={COPY_LABELS[status]} title={COPY_LABELS[status]}>
          <CopyIcon size={14} />
        </button>
      )}
      {onEdit && (
        <button type="button" className="eve-message-action" onClick={onEdit} disabled={isBusy} aria-label="Edit message" title="Edit message">
          <Pencil size={14} />
        </button>
      )}
      {onRetry && (
        <button type="button" className="eve-message-action" onClick={onRetry} disabled={isBusy} aria-label="Answer again" title="Answer again">
          <RotateCcw size={14} />
        </button>
      )}
    </div>
  )
}
