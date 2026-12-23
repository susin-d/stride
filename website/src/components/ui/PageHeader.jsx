/**
 * PageHeader — canonical toolbar / action row, rendered by PageTemplate.
 * The topbar displays the active route label; pages use PageHeader
 * for contextual actions, optional description/meta, and back navigation
 * on detail views without duplicating top-level page headings.
 */
export function PageHeader({
  backAction,
  title,
  description,
  meta,
  actions,
  className = '',
}) {
  const hasMain = Boolean(backAction || description || meta)
  return (
    <header className={`page-header is-toolbar ${hasMain ? 'has-main' : ''} ${className}`.trim()}>
      {hasMain && (
        <div className="page-header-main">
          {backAction && <div className="page-header-back">{backAction}</div>}
          {((backAction && title) || description || meta) && (
            <div className="page-header-copy">
              {backAction && title && <h1 className="page-header-detail-title">{title}</h1>}
              {description && <p className="page-header-description">{description}</p>}
              {meta && <div className="page-header-meta">{meta}</div>}
            </div>
          )}
        </div>
      )}
      {actions && <div className="page-header-actions">{actions}</div>}
    </header>
  )
}
