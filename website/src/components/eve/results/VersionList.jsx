import { RotateCcw } from 'lucide-react'

const TIME_FORMAT = { dateStyle: 'medium', timeStyle: 'short' }

export function VersionList({ versions, isBusy, onRestore }) {
  return (
    <ul className="eve-version-list" aria-label="Older versions">
      {versions.map(({ version, title, saved_at: savedAt }) => (
        <li key={version}>
          <span><strong>Version {version}</strong> <small>{new Date(savedAt).toLocaleString(undefined, TIME_FORMAT)} · {title}</small></span>
          <button type="button" className="secondary-button" disabled={isBusy} onClick={() => onRestore(version)}>
            <RotateCcw size={13} aria-hidden="true" /> Restore
          </button>
        </li>
      ))}
    </ul>
  )
}
