import { useEffect, useState } from 'react'
import { Plus } from 'lucide-react'
import { searchLinkableRecords } from '../../lib/linksApi'
import { SearchBar } from '../ui'
import { describeRecord, LINK_KINDS, linkCandidates } from './linkKinds'

const SEARCH_DELAY_MS = 250

/** Finds a record to link, or makes a new task for this one. */
export function LinkPicker({ record, linked, busy, onPick, onCreateTask, onError }) {
  const [query, setQuery] = useState('')
  const [found, setFound] = useState(null)
  const title = query.trim()

  useEffect(() => {
    let active = true
    const timer = window.setTimeout(async () => {
      try {
        const records = await searchLinkableRecords(title)
        if (active) setFound(records)
      } catch (failure) {
        if (active) onError(failure.message)
      }
    }, title ? SEARCH_DELAY_MS : 0)
    return () => {
      active = false
      window.clearTimeout(timer)
    }
  }, [title, onError])

  const candidates = linkCandidates(found ?? [], record, linked)

  return (
    <div className="link-picker">
      <SearchBar value={query} onChange={setQuery} placeholder="Search tasks, projects, contacts…" ariaLabel="Search records to link" autoFocus />
      <ul className="link-picker-results" aria-label="Records to link">
        {candidates.map((candidate) => {
          const { icon: Icon } = LINK_KINDS[candidate.kind]
          return (
            <li key={`${candidate.kind}-${candidate.id}`}>
              <button type="button" className="link-picker-option" onClick={() => onPick(candidate)} disabled={busy}>
                <Icon size={15} aria-hidden="true" />
                <span className="linked-record-copy">
                  <strong>{candidate.title}</strong>
                  <small>{describeRecord(candidate)}</small>
                </span>
              </button>
            </li>
          )
        })}
        {title && (
          <li>
            <button type="button" className="link-picker-option" onClick={() => onCreateTask(title)} disabled={busy}>
              <Plus size={15} aria-hidden="true" />
              <span className="linked-record-copy"><strong>New task “{title}”</strong></span>
            </button>
          </li>
        )}
      </ul>
      {found && !candidates.length && !title && <p className="linked-records-note">There is nothing else to link yet.</p>}
    </div>
  )
}
