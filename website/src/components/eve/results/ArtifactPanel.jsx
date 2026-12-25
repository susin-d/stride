import '../../../styles/components/eve-slides.css'
import { useRef, useState } from 'react'
import { Download, History, Pencil, Printer } from 'lucide-react'
import { downloadArtifact } from '../../../lib/eveArtifactsApi'
import { printElement } from '../../../lib/printElement'
import { Alert, LoadingState } from '../../ui'
import { DocumentEditor } from './DocumentEditor'
import { DocumentPreview } from './DocumentPreview'
import { PanelFrame } from './PanelFrame'
import { SlidesPreview } from './SlidesPreview'
import { useArtifact } from './useArtifact'
import { VersionList } from './VersionList'

const FORMATS = {
  document: [['docx', 'Word'], ['md', 'Markdown']],
  presentation: [['pptx', 'PowerPoint']],
}

/** A document or presentation: preview, edit, older versions and download. */
export function ArtifactPanel({ id, latestVersion, onClose }) {
  const { artifact, error, setError, isSaving, save, restore } = useArtifact(id, latestVersion)
  // The version that is being edited; Eve may save a newer one meanwhile
  const [editing, setEditing] = useState(null)
  const [showsVersions, setShowsVersions] = useState(false)
  const previewRef = useRef(null)

  if (!artifact) {
    return (
      <PanelFrame title={error ? 'Not available' : 'Opening…'} onClose={onClose}>
        {error ? <Alert variant="error">{error}</Alert> : <LoadingState label="Opening" />}
      </PanelFrame>
    )
  }

  const isDocument = artifact.kind === 'document'
  const attempt = async (action) => {
    setError('')
    try {
      await action()
    } catch (actionError) {
      setError(actionError.message)
    }
  }
  const saveEdit = async (changes) => {
    if (await save(changes, editing.version)) setEditing(null)
  }

  const toolbar = !editing && (
    <>
      {FORMATS[artifact.kind].map(([format, label]) => (
        <button key={format} type="button" className="secondary-button" onClick={() => attempt(() => downloadArtifact(artifact, format))}>
          <Download size={14} aria-hidden="true" /> {label}
        </button>
      ))}
      <button
        type="button"
        className="secondary-button"
        title="Opens the print dialog, where you can save a PDF"
        onClick={() => attempt(() => printElement(previewRef.current, { title: artifact.title, className: `print-${artifact.kind}` }))}
      >
        <Printer size={14} aria-hidden="true" /> PDF
      </button>
      <span className="eve-result-toolbar-end">
        {isDocument && (
          <button type="button" className="icon-button" onClick={() => setEditing(artifact)} aria-label="Edit" title="Edit"><Pencil size={15} /></button>
        )}
        {artifact.previous_versions.length > 0 && (
          <button type="button" className="icon-button" onClick={() => setShowsVersions((shown) => !shown)} aria-expanded={showsVersions} aria-label="Older versions" title="Older versions"><History size={15} /></button>
        )}
      </span>
    </>
  )

  return (
    <PanelFrame
      title={artifact.title}
      detail={isDocument ? `Version ${artifact.version}` : `${artifact.content.slides.length} slides · Version ${artifact.version}`}
      toolbar={toolbar}
      notice={error && <Alert variant="error" onDismiss={() => setError('')}>{error}</Alert>}
      onClose={onClose}
    >
      {showsVersions && !editing && <VersionList versions={artifact.previous_versions} isBusy={isSaving} onRestore={restore} />}
      {editing ? (
        <DocumentEditor artifact={editing} isSaving={isSaving} onSave={saveEdit} onCancel={() => setEditing(null)} />
      ) : (
        <div ref={previewRef}>
          {isDocument ? <DocumentPreview artifact={artifact} /> : <SlidesPreview artifact={artifact} />}
        </div>
      )}
    </PanelFrame>
  )
}
