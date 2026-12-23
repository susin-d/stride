import { useContext } from 'react'
import { createPortal } from 'react-dom'
import { ArrowLeft } from 'lucide-react'
import { HeaderTabsContext } from './headerTabsContext'
import { PageHeader } from './PageHeader'

/**
 * PageTemplate — the single layout every /app page renders into.
 *
 * Slots always appear in this order, and empty ones take no space:
 *   tabs → header → notices → toolbar → metrics → children → footer → overlays
 *
 * Props:
 *   title       - page name; screen-reader heading, or visible on detail pages (onBack)
 *   variant     - 'flow' (page scrolls) | 'fill' (fills the viewport, panes scroll)
 *   nested      - true when rendered inside another PageTemplate (no page heading)
 *   tabs        - <TabNav />, shown in the topbar (inline when hub tabs already fill it)
 *   onBack      - detail pages: back handler, paired with backLabel
 *   description, meta, actions - PageHeader content
 *   header      - replaces the PageHeader row when a page needs a custom one
 *   notices     - alerts and undo banners
 *   toolbar     - <FilterBar /> or an equivalent control row
 *   metrics     - <MetricGrid /> or an equivalent summary row
 *   footer      - load-more button or status bar
 *   overlays    - modals, dialogs and toasts
 */
export function PageTemplate({
  title,
  variant = 'flow',
  nested = false,
  tabs,
  onBack,
  backLabel = 'Back',
  description,
  meta,
  actions,
  header,
  notices,
  toolbar,
  metrics,
  footer,
  overlays,
  className = '',
  children,
  ...rest
}) {
  const headerTabsSlot = useContext(HeaderTabsContext)
  const hasHeader = Boolean(onBack || description || meta || actions)
  const backAction = onBack && (
    <button type="button" className="page-back-button" onClick={onBack}>
      <ArrowLeft size={16} aria-hidden="true" /> {backLabel}
    </button>
  )

  return (
    <section className={`page-template page-template--${variant} ${className}`.trim()} {...rest}>
      {!nested && !onBack && <h1 className="visually-hidden">{title}</h1>}
      {tabs && headerTabsSlot ? createPortal(tabs, headerTabsSlot) : tabs}
      {header ?? (hasHeader && (
        <PageHeader
          backAction={backAction}
          title={title}
          description={description}
          meta={meta}
          actions={actions}
        />
      ))}
      {notices && <div className="page-template-notices">{notices}</div>}
      {toolbar}
      {metrics}
      <div className="page-template-body">{children}</div>
      {footer && <div className="page-template-footer">{footer}</div>}
      {overlays}
    </section>
  )
}
