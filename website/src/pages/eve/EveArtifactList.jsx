import '../../styles/components/eve-results.css'
import { useCallback, useEffect, useState } from 'react'
import { Trash2 } from 'lucide-react'
import { ArtifactCard } from '../../components/eve/results/ArtifactCard'
import { closeResult, useOpenedResult } from '../../components/eve/results/openResult'
import { Alert, ConfirmDialog, SectionHeading } from '../../components/ui'
import { deleteArtifact, listArtifacts } from '../../lib/eveArtifactsApi'

/** All documents, presentations and code files made with Eve, whichever chat they come from. */
export function EveArtifactList({ onOpen }) {
  const [page, setPage] = useState({ items: [], next_cursor: null, has_more: false })
  const [error, setError] = useState('')
  const [toDelete, setToDelete] = useState(null)
  const opened = useOpenedResult()

  const load = useCallback(async (cursor = null) => {
    try {
      const loaded = await listArtifacts(cursor)
      setPage((current) => ({ ...loaded, items: cursor ? [...current.items, ...loaded.items] : loaded.items }))
      setError('')
    } catch (loadError) {
      setError(loadError.message)
    }
  }, [])
  useEffect(() => { load() }, [load])

  const remove = async () => {
    await deleteArtifact(toDelete.id)
    if (opened?.id === toDelete.id) closeResult()
    setToDelete(null)
    await load()
  }

  if (!page.items.length && !error) return null
  return (
    <section className="eve-artifact-list" aria-label="Documents, presentations and code">
      <SectionHeading title="Documents, presentations and code" />
      {error && <Alert variant="error">{error}</Alert>}
      <ul>
        {page.items.map((artifact) => (
          <li key={artifact.id}>
            <ArtifactCard artifact={artifact} detail={new Date(artifact.updated_at).toLocaleDateString(undefined, { dateStyle: 'medium' })} onOpen={onOpen}>
              <button type="button" className="icon-button" onClick={() => setToDelete(artifact)} aria-label={`Delete ${artifact.title}`} title="Delete"><Trash2 size={14} /></button>
            </ArtifactCard>
          </li>
        ))}
      </ul>
      {page.has_more && <button type="button" className="secondary-button" onClick={() => load(page.next_cursor)}>Show more</button>}
      <ConfirmDialog
        isOpen={Boolean(toDelete)}
        title="Delete"
        message={`Delete "${toDelete?.title}" with all its versions?`}
        confirmLabel="Delete"
        onConfirm={remove}
        onCancel={() => setToDelete(null)}
      />
    </section>
  )
}
