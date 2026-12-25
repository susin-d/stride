import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link2, X } from 'lucide-react'
import { linkRecords, loadLinkedRecords, unlinkRecords } from '../../lib/linksApi'
import { createTodo } from '../../lib/todosApi'
import { openAppPath } from '../../utils/openAppPath'
import { Alert } from '../ui'
import { describeRecord, LINK_KINDS, linkRef } from './linkKinds'
import { LinkPicker } from './LinkPicker'

const opensElsewhere = (event) => event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey

function LinkedRecord({ record, busy, onUnlink }) {
  const { icon: Icon, path } = LINK_KINDS[record.kind]
  const href = path(record.id)

  const open = (event) => {
    if (opensElsewhere(event)) return
    event.preventDefault()
    openAppPath(href)
  }

  return (
    <li className="linked-record">
      <a className={`linked-record-link ${record.done ? 'done' : ''}`} href={href} onClick={open}>
        <Icon size={16} aria-hidden="true" />
        <span className="linked-record-copy">
          <strong>{record.title}</strong>
          <small>{describeRecord(record)}</small>
        </span>
      </a>
      {record.linkId && (
        <button type="button" className="icon-button" onClick={() => onUnlink(record)} disabled={busy} aria-label={`Unlink ${record.title}`} title="Unlink">
          <X size={15} />
        </button>
      )}
    </li>
  )
}

/** Everything a saved record is linked with. Changes are saved right away; `onChanged` runs after each. */
export function LinkedRecords({ kind, recordId, onChanged }) {
  const record = useMemo(() => linkRef(kind, recordId), [kind, recordId])
  const [linked, setLinked] = useState(null)
  const [picking, setPicking] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const refresh = useCallback(async () => {
    try {
      setLinked(await loadLinkedRecords(record))
      setError('')
    } catch (failure) {
      setError(failure.message)
    }
  }, [record])

  useEffect(() => {
    void refresh()
    window.addEventListener('stride:sync-invalidate', refresh)
    return () => window.removeEventListener('stride:sync-invalidate', refresh)
  }, [refresh])

  const change = async (work) => {
    setBusy(true)
    setError('')
    try {
      await work()
      setPicking(false)
      await refresh()
      await onChanged?.()
    } catch (failure) {
      setError(failure.message)
    } finally {
      setBusy(false)
    }
  }

  const createTask = (title) => change(async () => {
    const task = await createTodo({ title })
    await linkRecords(record, { kind: 'todos', id: task.id })
  })

  return (
    <section className="linked-records" aria-label="Linked records" aria-busy={busy}>
      <div className="linked-records-heading">
        <h3>Linked records</h3>
        <button type="button" className="secondary-button" onClick={() => setPicking((open) => !open)} aria-expanded={picking}>
          <Link2 size={14} aria-hidden="true" /> {picking ? 'Close' : 'Link'}
        </button>
      </div>
      {error && <Alert variant="error" onDismiss={() => setError('')}>{error}</Alert>}
      {picking && (
        <LinkPicker
          record={record}
          linked={linked ?? []}
          busy={busy}
          onPick={(other) => change(() => linkRecords(record, other))}
          onCreateTask={createTask}
          onError={setError}
        />
      )}
      {linked?.length > 0 && (
        <ul className="linked-records-list">
          {linked.map((item) => (
            <LinkedRecord
              key={`${item.kind}-${item.id}`}
              record={item}
              busy={busy}
              onUnlink={({ linkId }) => change(() => unlinkRecords(linkId))}
            />
          ))}
        </ul>
      )}
      {linked?.length === 0 && !picking && (
        <p className="linked-records-note">Nothing linked yet. Link the tasks, people, documents or payments that belong here.</p>
      )}
    </section>
  )
}
