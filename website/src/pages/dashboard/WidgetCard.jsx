import { ArrowUpRight } from 'lucide-react'

/**
 * Clean Bento Cockpit tile shared by every dashboard card: section-colored icon
 * badge, title + count pill, optional KPI meta, open button, and a flex body
 * whose lists scroll quietly inside the viewport-fitted grid row.
 */
export function WidgetCard({ definition, children, total, meta, onOpen }) {
  const Icon = definition.icon
  const spans = Object.fromEntries(
    Object.entries(definition.spans).map(([columns, tracks]) => [`--span-${columns}`, tracks]),
  )

  return (
    <article className="dashboard-widget" data-widget={definition.id} style={spans}>
      <header className="dashboard-widget-header">
        <div className="dashboard-widget-title">
          {Icon && (
            <span className="dashboard-widget-icon" aria-hidden="true">
              <Icon size={14} strokeWidth={2.1} />
            </span>
          )}
          <h2>{definition.title}</h2>
          {total != null && <span className="dashboard-widget-count">{total}</span>}
        </div>
        <div className="dashboard-widget-header-right">
          {meta && <span className="dashboard-widget-meta">{meta}</span>}
          <button
            type="button"
            className="dashboard-widget-open"
            onClick={onOpen}
            aria-label={`Open ${definition.title}`}
          >
            <ArrowUpRight size={14} aria-hidden="true" />
          </button>
        </div>
      </header>
      <div className="dashboard-widget-body">{children}</div>
    </article>
  )
}
