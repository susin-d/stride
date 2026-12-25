import { useEffect, useRef } from 'react'
import { X } from 'lucide-react'

/** Header, scrolling content and close button of a result that is open beside the chat. */
export function PanelFrame({ title, detail, toolbar, notice, footer, children, onClose }) {
  const panelRef = useRef(null)

  // Opened with a button: go on in the panel. Opened by Eve: do not interrupt typing.
  useEffect(() => {
    if (document.activeElement?.closest?.('.eve-result-card')) panelRef.current?.focus()
  }, [])

  return (
    <aside
      ref={panelRef}
      className="eve-result-panel"
      aria-label={title || 'Result'}
      tabIndex={-1}
      onKeyDown={(event) => {
        if (event.key === 'Escape' && !event.defaultPrevented) onClose()
      }}
    >
      <header className="eve-result-header">
        <div>
          <h2 title={title}>{title}</h2>
          {detail && <small>{detail}</small>}
        </div>
        <button type="button" className="icon-button" onClick={onClose} aria-label="Close"><X size={16} /></button>
      </header>
      {toolbar && <div className="eve-result-toolbar">{toolbar}</div>}
      {notice}
      <div className="eve-result-body">{children}</div>
      {footer}
    </aside>
  )
}
