/** Workspace totals as large figures beside the greeting; each one opens its page. */
export function HeadlineStats({ stats }) {
  return (
    <div className="headline-stats" role="group" aria-label="Workspace summary">
      {stats.map(({ id, value, label, onOpen }) => (
        <button key={id} type="button" onClick={onOpen}>
          <strong>{value}</strong>
          <span>{label}</span>
        </button>
      ))}
    </div>
  )
}
