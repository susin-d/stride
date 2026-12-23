import { ArrowUpRight } from 'lucide-react'

/**
 * Tile shared by every dashboard card: title, round open button, and a body
 * coloured by the sidebar section the card belongs to (`data-widget`).
 */
export function WidgetCard({ definition, children, total, onOpen, className = '' }) {
  return (
    <article className={`dashboard-widget ${className}`.trim()} data-widget={definition.id}>
      <header className="dashboard-widget-header">
        <h2>
          {definition.title}
          {total != null && <span className="dashboard-widget-count">{total}</span>}
        </h2>
        <button type="button" className="dashboard-widget-open" onClick={onOpen} aria-label={`Open ${definition.title}`}>
          <ArrowUpRight size={18} aria-hidden="true" />
        </button>
      </header>
      <div className="dashboard-widget-body">{children}</div>
    </article>
  )
}
