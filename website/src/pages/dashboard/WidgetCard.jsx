import { ArrowUpRight } from 'lucide-react'

/**
 * Tile shared by every dashboard card: title, round open button, and a body
 * coloured by the sidebar section the card belongs to (`data-widget`). Its
 * width at each column count comes from `packTiles`.
 */
export function WidgetCard({ definition, children, total, onOpen }) {
  const spans = Object.fromEntries(
    Object.entries(definition.spans).map(([columns, tracks]) => [`--span-${columns}`, tracks]),
  )
  return (
    <article className="dashboard-widget" data-widget={definition.id} style={spans}>
      <header className="dashboard-widget-header">
        <h2>
          {definition.title}
          {total != null && <span className="dashboard-widget-count">{total}</span>}
        </h2>
        <button type="button" className="dashboard-widget-open" onClick={onOpen} aria-label={`Open ${definition.title}`}>
          <ArrowUpRight size={16} aria-hidden="true" />
        </button>
      </header>
      <div className="dashboard-widget-body">{children}</div>
    </article>
  )
}
